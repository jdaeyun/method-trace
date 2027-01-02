# Statistical methods

This document sets out the estimators, intervals and assumption checks implemented in `src/accuracy.py`, `src/ppi.py`, `src/make_map.py`, `src/map_numbers.py`, `src/sampling.py`, `annotation/compare.py` and `annotation/agree.py`. For each method it separates the standard formula from the finite-sample adjustments made in MethodTrace, and states the assumptions under which the numbers hold.

For a simulation check of the PPI++ intervals on a development sample, see [ppi_coverage.md](ppi_coverage.md). For the commands and which estimate to report, see [rates.md](rates.md); for file formats and how the code works, [architecture/outputs.md](architecture/outputs.md).

---

## Why PPI++ and DSL, and when Rogan-Gladen

Reading thousands of papers by hand is rarely feasible, and counting a tool's raw hits treats its errors as reporting: a raw rate is biased, and its interval does not cover the tool's error.

The classical correction, **Rogan-Gladen**, measures sensitivity ($`Se`$) and specificity ($`Sp`$) on an evaluation sample and inverts the error. It needs assumptions that may not hold across a corpus of papers:

- *Transportability*: $`Se`$ and $`Sp`$ measured on one set of papers hold for the mapped papers, although wording, journal styles and PDF layouts differ between fields, publishers and years.
- *Non-differential error* (for group comparisons): $`Se`$ and $`Sp`$ are the same in every group, for example in older and newer papers.
- *Conditional independence of errors* (for co-occurrence): given the true values, errors on two items occur independently. This fails when one reading problem, such as a missed Methods heading, hides several items of the same paper.

**Prediction-powered inference** (PPI, Angelopoulos et al., 2023; used here as **PPI++**) and **design-based supervised learning (DSL)** replace these assumptions about the tool by one about the design: a person judges a random (or stratified random) sample of the mapped papers themselves. On that sample the difference between the person's and the tool's values is seen directly, and it corrects the tool's summary over the other papers. Both were written with machine-learning predictions in mind (DSL: annotations by large language models), but they do not depend on how the predictions are made, so rules can take their place.

- *Valid whatever the tool's accuracy*: nothing is assumed about $`Se`$, $`Sp`$, equal errors in groups or independent errors. What removes the bias is the correction measured on the judged sample. The weight $`\hat{\lambda}`$ decides only how much the tool's values are used: with a tool that agrees well with people the interval is narrower than that of the judged sample alone; with a poor tool $`\hat{\lambda}`$ goes towards $`0`$ and the result towards that of the judged sample.
- *When they do not pay*: the interval must also cover what the correction adds. With few judged papers and a tool that agrees little it can be wider than that of the judged sample alone (`gain` below 1; Section 3).
- *What they do need*: a random sample, judgements that are right (an error of the person is not corrected), and enough judged papers, since the intervals are approximate (Section 3).
- *One judged sample for both*: PPI++ (`--reference`) gives rates, a few group differences and co-occurrence in MethodTrace. DSL (`--dsl`) writes the input for regressions in R, such as a trend over many years or several covariates at once, where separate PPI++ estimates would leave too few judged papers per group.

**Rogan-Gladen (`--accuracy`)** remains for the case that no random sample of the mapped papers can be judged and only $`Se`$ and $`Sp`$ from another evaluation sample are known. State its assumptions next to the results.

---

## 1. Common estimand and missing values

### Superpopulation estimand
Every interval in MethodTrace is for the **superpopulation** behind the set of papers, the broader literature from which they were drawn, rather than for the exact files on disk. The corrected rates (Rogan-Gladen, combined, PPI++) estimate the reporting probability $`\pi`$ in it. A raw rate estimates something else: the probability $`p = Se\,\pi + (1 - Sp)(1 - \pi)`$ that the *tool* finds the item, and its interval does not cover the tool's error. No finite-population correction is applied. When the judged sample is a large fraction of the mapped papers, empirical coverage against the mapped set's own proportion runs above 95% (see [ppi_coverage.md](ppi_coverage.md)).

The intervals treat papers as independent. Papers of one journal or publisher resemble each other (a journal may require a statement of every author), so the intervals for the broader literature are too narrow, the more so the more papers a journal has in the corpus. A rate for the mapped papers themselves (PPI++ with a random sample of them) is not affected in this way. For the broader literature, `--cluster journal` gives PPI++ rates and differences that allow for it ([Cluster-Robust PPI++](#cluster-robust-ppi-ppi_cluster---cluster)).

### Unread papers
Papers that the batch could not read (damaged PDF, scanned PDF without a text layer, unreadable XML) have empty cells in `paper_item_table.csv`. In a table made by another tool or an LLM an empty cell (or `NA`, `nan`) means that it gave no answer, and is treated in the same way. Every estimator — raw rates, Rogan-Gladen and combined rates, co-occurrence, PPI++ and DSL input — excludes unread papers, so all outputs share the same target population: **papers the tool can read**. If unreadable papers differ systematically in their reporting (for example, older scanned PDFs), estimates apply only to readable papers and that limitation should be stated alongside the results.

### Missing reference judgements (`unclear`, `n/a`, empty)
In a filled reference-standard workbook, a row marked `unclear`, `n/a` or left blank has no binary (`0`/`1`) reference value for that item:
- `annotation/compare.py` drops the row from that item's $`2 \times 2`$ table (and from pairwise/group checks involving it).
- `methodtrace map --known` treats the paper as one with only the tool's value for that item in `rates.csv` and `differences.csv`.
- `methodtrace map --reference` (PPI++) counts the paper among the unjudged papers for that item (recording the count in `judged_no_value`) and assumes missingness is at random (MAR) conditional on the stratum.
- With `--eligible`, the item of a paper that is not eligible is not needed, and an eligible paper without a value is represented by the other eligible judged papers of its stratum (Section 3).
- `methodtrace map --dsl` sets `COL_labelled = 0` for that item and adjusts the item-specific selection probability `COL_sample_prob` accordingly (Section 3).

Throughout this document, $`z = \Phi^{-1}(0.975) \approx 1.959964`$ (`Z = 1.959963984540054`).

---

## 2. Raw rates and Wilson intervals

Code: `src/accuracy.py` (`wilson`), `src/ppi.py` (`wilson`).

For $`k`$ papers in which the tool found an item out of $`n`$ readable papers, the raw rate is $`\hat{p} = k / n`$. Its 95% confidence interval is the **Wilson score interval**:

```math
\text{centre} = \frac{\hat{p} + z^2 / (2n)}{1 + z^2 / n}, \qquad \text{half} = \frac{z\sqrt{\hat{p}(1 - \hat{p}) / n + z^2 / (4n^2)}}{1 + z^2 / n}
```

```math
\text{CI}_{95\%} = \bigl[\max(0,\, \text{centre} - \text{half}),\; \min(1,\, \text{centre} + \text{half})\bigr]
```

In `src/ppi.py`, the exact endpoints $`0`$ (when $`k = 0`$) and $`1`$ (when $`k = n`$) are returned directly to avoid floating-point rounding drift.

---

## 3. Prediction-powered inference (PPI++), stratified PPI++ and DSL input

Code: `src/ppi.py` (`ppi_mean`, `ppi_stratified`, `ppi_difference`, `ppi_among`, `ppi_number`, `ppi_number_difference`, `screening`, `ppi_cluster`, `ppi_cluster_difference`, `ppi_pair`, `dsl_rows`), `src/make_map.py` (`ppi_rates`, `ppi_differences`, `ppi_cooccurrence`, `screening_rows`, `cluster_note`, `strata_of`), `src/map_numbers.py` (`map_numbers`), `src/sampling.py` (`draw`).

### Standard PPI++ estimator (`ppi_mean`)
Given a random sample of $`n`$ hand-judged readable papers $`L = \{(y_i, f_i)\}_{i=1}^n`$ (reference $`y_i \in \{0,1\}`$, tool $`f_i \in \{0,1\}`$, or a score from $`0`$ to $`1`$, [below](#scores-in-place-of-01-values)) and $`N`$ unjudged readable papers $`U = \{f_j\}_{j=1}^N`$ from the same corpus, the PPI++ estimator (Angelopoulos, Duchi & Zrnic, 2026) is:

```math
\hat{\theta} = \hat{\lambda}\,\bar{f}_U + \frac{1}{n}\sum_{i \in L}(y_i - \hat{\lambda} f_i)
```

with power-tuning weight, chosen to minimise the asymptotic variance, so that the estimator is asymptotically no less efficient than the labelled sample alone:

```math
\hat{\lambda} = \mathrm{clip}_{[0, 1]}\!\left(\frac{\widehat{\mathrm{Cov}}_L(y, f_L)}{(1 + n / N)\,\widehat{\mathrm{Var}}_{L \cup U}(f)}\right)
```

The paper clips $`\hat{\lambda}`$ to $`[0, 1]`$ to keep other estimation problems convex; a mean does not need it. Here it only removes sampling noise and negative weights: for $`0/1`$ values the optimal weight is $`(\Pr(y = 1 \mid f = 1) - \Pr(y = 1 \mid f = 0)) / (1 + n/N)`$, which is never above 1, and is negative only for a tool that is wrong more often than chance. $`\widehat{\mathrm{Cov}}_L`$ and $`\widehat{\mathrm{Var}}`$ use the $`m - 1`$ sample denominator, and $`\hat{\lambda} = 0`$ if $`N = 0`$ or $`\widehat{\mathrm{Var}}_{L \cup U}(f) = 0`$. The asymptotic variance is

```math
\widehat{V}_0 = \hat{\lambda}^2 \frac{\widehat{\mathrm{Var}}_U(f)}{N} + \frac{\widehat{\mathrm{Var}}_L(y - \hat{\lambda} f)}{n}.
```

### Scores in place of 0/1 values
The tool's value $`f`$ may also be a score from $`0`$ to $`1`$: an LLM's probability of "yes", or the share of "yes" in several runs (a column of the mapped table with such numbers; read by `tool_value` in `src/ppi.py`). The reference $`y`$ stays $`0/1`$.

- *Why it is valid*: $`\mathbb{E}[y] = \lambda\,\mathbb{E}[f] + \mathbb{E}[y - \lambda f]`$ holds for any function $`f`$ of the paper and any $`\lambda`$. Nothing in the estimator, its variance, the strata, the clusters or the co-occurrence needs $`f`$ to be $`0/1`$ or a calibrated probability. A poor score costs width, not validity.
- *Upper limit of $`\hat{\lambda}`$*: for scores the best weight can be above 1, for example when all scores lie between $`0.45`$ and $`0.55`$. The limit is therefore $`1 / (\max f - \min f)`$ over all papers of the estimate (`_limit`), which is 1 for $`0/1`$ values. It is the same as stretching the scores to $`[0, 1]`$ first, so the rate and its interval do not depend on the scale of the scores. With all scores equal $`\hat{\lambda} = 0`$. The same holds for the clusters, whose $`\hat{\lambda}`$ is computed with the rate of the judged papers, not with one that depends on the limit.
- *Co-occurrence*: the tool's value for "both" is the product of the two scores.
- *What scores are not used for*: raw rates, Wilson intervals, observed co-occurrence and Rogan-Gladen count papers in which the tool found the item. A mean of scores is not such a share, so `rates.csv` and `cooccurrence.csv` leave the counts and rates of such items empty, and `--accuracy` does not correct them.
- *How well it works*: in a simulation over 96 settings ($`n`$ 20 to 200; $`N`$ 500 and 3,000; rates 0.05 to 0.5; exact probabilities, overconfident ones, ones squeezed into a narrow band, and the share of "yes" in 3 runs; 4,000 or 6,000 samples each) the coverage of the 95% interval was 0.947 or more. The interval was narrower than with the same scores cut at 0.5, but not by much: with 100 judged papers, 3,000 others and a rate of 0.2 the half-width was 0.073 against 0.077 for exact probabilities, and 0.071 against 0.073 for 3 runs. In five more settings (5 runs per paper; strata, 90 clusters, share of both, conditional share, $`\phi`$; 2,400 samples each) the coverage was 0.958 to 0.964, and the intervals 4% narrower.

### MethodTrace small-sample term ($`2/n^2`$)
The interval of the PPI++ paper is $`\hat{\theta} \pm z\sqrt{\widehat{V}_0}`$, with a coverage guarantee as $`n \to \infty`$. MethodTrace uses

```math
\widehat{V} = \widehat{V}_0 + \frac{2}{n^2}, \qquad \text{CI}_{95\%} = \mathrm{clip}_{[0,1]}\!\bigl(\hat{\theta} \pm z\sqrt{\widehat{V}}\bigr).
```

**The term $`2/n^2`$ is ours; it is not part of PPI++.**

- *Why it is needed*: $`y`$ and $`f`$ are $`0/1`$ values. With an accurate tool, $`y_i - \hat{\lambda} f_i`$ is nearly the same for every judged paper but the few where the tool and the reference disagree. With an error rate of 1% and $`n = 100`$ there is one such paper on average, often none. The number of rare events is not close to normal, and its variance is estimated from those same few events: with none, $`\widehat{V}_0`$ says that the tool makes no error; with one or two it is still too small, more so when all errors go the same way. A Wald interval for a rare proportion fails for the same reason. When $`N`$ is small the first term of $`\widehat{V}_0`$ hides the problem; in a large corpus it does not.
- *Why this size*: at $`\hat{\lambda} = 1`$ a disagreement adds about $`1/n^2`$ to $`\widehat{V}_0`$, so $`2/n^2`$ is about what two more disagreements would add, one in each direction (the reference has the item and the tool does not, and the reverse), which leave the estimate where it is. This is the idea of the Bonett-Price (2012) interval for a difference of paired proportions, which adds one observation to each of the two cells where the pair disagrees (and 2 to $`n`$, which is not done here). The Agresti-Min (2005) interval adds half an observation to each of the four cells, so one disagreement in all: about $`1/n^2`$. The size here was chosen by simulation ($`1/n^2`$ was too small, $`3/n^2`$ wider than needed). It is not a constant that follows from theory: with $`z^2/2 = 1.92`$ in place of 2, as in the Agresti-Coull interval for one proportion, the half-width would change by about 2% at most.
- *The idea is older than PPI*: for $`0/1`$ values, a rate from a fallible classification of many papers and an error-free one of some of them is the "double sampling" of Tenenbein (1970). His estimate corrects each of the tool's two groups by its own judged papers; PPI++ corrects both together. The usual interval fails there for the same reason. Lee and Choi (2009) add four made-up judged papers, half a one to each of the four combinations of reference and tool, before they compute it, in the manner of Agresti and Coull. That changes the estimate too; the term here changes only the width.
- *Why the estimate is not moved*: made-up papers change the estimate as well as its variance. Agresti and Coull draw it towards 0.5, Bonett and Price draw a difference towards 0, and Lee and Choi draw the share with the item in each of the tool's two groups towards 0.5. Here the estimate stays that of PPI++, so the table has the rate the published method gives, and only the width is ours. A term in the variance also needs no decision on what a made-up paper is for scores, strata, clusters or pairs of items. And the pull of made-up papers depends on $`n`$: at a rate of 0.02 with $`Se`$ / $`Sp`$ 0.80 / 0.95, one made-up paper in each of the two cells of disagreement puts the estimate 1.2 percentage points too high on average with 50 judged papers and 0.3 with 200, so two years with the same rate would seem to differ. (The estimate of PPI++ has a [bias of its own](#finite-sample-bias-of-ppi), there 0.4 and 0.1 points too low; at some other rates the two biases partly cancel.) The reason is not a better interval: in 600 settings drawn at random ($`n`$ 20 to 400; rates 0.015 to 0.985; many unjudged papers; 10,000 samples each) the interval with these two made-up papers in place of the term was 4% narrower, with a lowest coverage of 0.933 against 0.939. With half a paper in each of the four cells it was 7% narrower, and the lowest coverage was 0.87.
- *Exact intervals exist, but not here*: no interval for counts covers every rate with exactly 95%, but one can be built that covers with 95% or more, by going through all possible samples and taking the worst case over the tool's error rates. Raats and Moors (2000) do so for an upper limit in Tenenbein's setting; Lu, Wang, and Xie (2024) for the weighted sum of two proportions, which the rate becomes when the share of papers in which the tool has the item is known. In a trial for many unjudged papers ($`n`$ 20, 40 and 100; that share 0.05 to 0.5), such an interval made from the one here had a lowest coverage of 0.95, against 0.93 to 0.95 for the one here, and a mean width of 0.83 to 1.18 times its width. So the simple term loses little. It is weakest where the tool finds the item in nearly no paper or in nearly all: a search over all shares from 0.02 to 0.98 and all error rates ($`n`$ 30, 50 and 100, computed over all samples) found a lowest coverage of 0.91 to 0.93, at shares near 0.05 or 0.97 and with good tools too. Of the points tried at random no more than 0.1% were below 0.93. The exact interval takes far more computing. It was also tried for two small strata (see Stratified PPI++) and for two items with a tool that says nothing (see Co-occurrence), but not for fewer unjudged papers or scores; for clusters see Cluster-Robust PPI++.
- *The 2 is chosen for 95% intervals*, the only ones given here. When no judged paper has the item and the tool finds it nowhere, the interval ends at $`z\sqrt{c}/n`$ for a term $`c/n^2`$, and a rate just above that is missed with probability about $`e^{-z\sqrt{c}}`$. For $`c = 2`$ that is 6% at the 95% level and 10% at the 90% level, but 2.6% at the 99% level, where the 2 is too small. Over all possible samples in 880 settings ($`n`$ 20 to 160, many unjudged papers) the lowest coverage with $`c = 2`$ was 0.897, 0.939 and 0.975 at the levels 90%, 95% and 99%; at 99%, $`c = z^2/2 = 3.32`$ gave 0.990.
- *No guarantee for finite samples*: the coverage is near 0.95 or above in the settings tried, and exactly 0.95 only as $`n`$ grows. The case above shows that it is not 0.95 or more for every rate, tool and $`n`$.
- *It also covers the estimated $`\hat{\lambda}`$*: $`\widehat{V}_0`$ takes $`\hat{\lambda}`$ as known, though it is estimated from the same judged papers, so it is a little too small (for control variates in general see Owen 2013, section 8.9). For $`N \to \infty`$ and $`0/1`$ values the missing part is to first order $`\{2\sigma^2 + \lambda^2 (1 - 2p)^2\}/n^2`$, with $`\sigma^2 = \mathrm{Var}(y - \lambda f)`$ and $`p`$ the share of papers in which the tool has the item: at most $`1/n^2`$, near it for a rare item and an accurate tool. (With $`\lambda`$ from the judged papers alone, a regression, it is $`2\{(1 - p)v_1 + p v_0\}/n^2 \le 0.5/n^2`$, where $`v_1`$ and $`v_0`$ are the variances of $`y`$ among the papers with and without the item by the tool.) Limiting $`\hat{\lambda}`$ to 1 makes it smaller. This is a side effect and no proof of the coverage: the term is no upper bound for what goes wrong with rare disagreements, which is not only a matter of the variance.
- *What it replaces*: the term is always added, without cases. It also covers a judged sample in which no paper, or every paper, has the item: then $`\hat{\lambda} = 0`$, $`\hat{\theta} \in \{0, 1\}`$ and the interval reaches $`z\sqrt{2}/n \approx 2.8/n`$ from the end (compare the "rule of three", $`3/n`$).
- *Large samples*: $`2/n^2`$ is of order $`1/n^2`$ against a $`\widehat{V}_0`$ of order $`1/n`$, so the asymptotic guarantee and efficiency of PPI++ are unchanged.
- *How well it works*: in a simulation over 8,640 settings ($`n`$ 10 to 500; $`N`$ 500, 2,000 and 100,000; rates 0.01 to 0.98; $`Se`$ 0.6 to 1, $`Sp`$ 0.9 to 1; 4,000 samples each) the coverage of the 95% interval was 0.94 or more in over 99% of the settings and never below 0.92. Its cost is width: for $`n`$ up to about 50 the interval covers more than 95% (often 98% or more) and is wider than it needs to be. The size of the term was chosen with such simulations, so they are not an independent check of it. For results on real papers see [ppi_coverage.md](ppi_coverage.md).
- *A check that was not used to choose the term*: 1,320 settings drawn at random (sample sizes, rates, tools, strata and clusters; the ranges and the limits for passing were written down before the run) for the rates, scores, strata, clusters and co-occurrence. The lowest coverage in a setting was 0.93 for each of these measures, and the median 0.96 to 0.99. For the rates without the term the median was 0.92 and the lowest 0.12. In 34 of the 240 settings with clusters fewer than 200 of the 600 samples gave an interval, and these settings are not counted. Below 10 effective clusters no interval is given (see Cluster-Robust PPI++), and these settings had 5 to 9.5 on average; 19 of them gave none at all. A coverage from so few samples says little (from 200, it is known only to about $`\pm 0.03`$), and the lowest over all settings would then show chance. The limit of 200 was written down before the run. Taken together, the 954 intervals of these settings held the rate in 98.5% of the cases.

**The labelled sample alone**, given for comparison (`sample_rate`), has the interval one would use without a tool, the Wilson interval of Section 2. With the widths of the two intervals as given,

```math
\text{gain} = \left(\frac{\text{width of the Wilson interval}}{\text{width of the PPI++ interval}}\right)^2,
```

about how many times more judged papers the sample alone would need for the same width. Below $`1`$ the sample alone has the narrower interval; the note says so. `gain` is empty when the PPI++ interval has no width (an estimate far outside $`[0, 1]`$). With the term $`2/n^2`$ in the sample's interval as well, as up to 0.4.0, few judged papers made PPI++ look better than it is: at a rate of 0.5 and $`Se`$ / $`Sp`$ 0.95 / 0.98 the interval was shown as 38% narrower with 20 judged papers, but it is 19% narrower than Wilson's; with 100 papers the two comparisons give 52% and 49%. With 10 judged papers PPI++ is 17% wider than Wilson there.

**Other details:**
1. *Minimum labelled size*: groups with $`n < \text{MIN\_LABELLED} = 10`$ return no PPI estimate (noted).
2. *Clipping*: $`\hat{\theta}`$ and both ends of the interval are kept within $`[0, 1]`$; when $`\hat{\theta}`$ itself fell outside, the `note` column says so.
3. *Single unjudged paper ($`N = 1`$)*: $`\widehat{\mathrm{Var}}_U(f)`$ is not defined for one observation; $`\widehat{\mathrm{Var}}_{L \cup U}(f)`$ is used in its place.

### How many papers to judge
`MIN_LABELLED` is the least that gives a number, not a sample size to aim for: with 10 judged papers the small-sample term alone makes the interval $`\pm 0.28`$. Half-widths of the 95% interval in a simulation (5,000 mapped papers, for $`\phi`$ 2,000; at least 1,000 samples each):

| Estimate | Tool ($`Se`$ / $`Sp`$) | $`n = 10`$ | 50 | 100 | 200 | 400 |
|---|---|---|---|---|---|---|
| Rate of 0.5 | 0.95 / 0.98 | 0.30 | 0.08 | 0.05 | 0.03 | 0.02 |
| | 0.80 / 0.95 | 0.33 | 0.11 | 0.07 | 0.05 | 0.03 |
| | judged sample alone (Wilson) | 0.25 | 0.13 | 0.10 | 0.07 | 0.05 |
| Rate of 0.1 | 0.95 / 0.98 | 0.18 | 0.07 | 0.04 | 0.03 | 0.02 |
| | 0.80 / 0.95 | 0.19 | 0.08 | 0.05 | 0.03 | 0.02 |
| | judged sample alone (Wilson) | 0.18 | 0.08 | 0.06 | 0.04 | 0.03 |
| Difference of two groups with rate 0.5 ($`n`$ in each) | 0.95 / 0.98 | 0.42 | 0.11 | 0.07 | 0.04 | 0.03 |
| | 0.80 / 0.95 | 0.47 | 0.15 | 0.10 | 0.07 | 0.05 |
| $`\phi = 0.3`$, rates 0.5 and 0.4 | 0.95 / 0.98 | | 0.22 | 0.13 | 0.09 | 0.06 |
| | 0.80 / 0.95 | | 0.29 | 0.19 | 0.12 | 0.09 |

As a rough guide: 100 or more judged papers for a rate, 50 to 100 in each group for a difference, 200 or more for $`\phi`$ (more for rare items). With `--strata`, every stratum of every group needs at least 10 judged papers: `--strata year --by journal` needs them for each year within each journal. So draw the sample by the groups that are to be compared, and use `--dsl` for many small groups or a trend.

**Drawing it** (`methodtrace workbook --from-batch RESULTS --sample N`, `src/sampling.py`): the papers are drawn without replacement, with equal probability, from the papers the batch could read. With `--strata COLUMN`, $`\min(N, N_h^{\text{all}})`$ papers are drawn from each stratum $`h`$ of $`N_h^{\text{all}}`$ readable papers, so $`\pi_i = \min(N, N_h^{\text{all}}) / N_h^{\text{all}}`$ (`sample_prob`), the value `--dsl --strata` finds when every drawn paper is judged. The same number in each stratum gives each one its own estimate; for the rate over all papers alone, a simple sample of the same total is about as good or better when the strata differ in size and not much in their rates. The order is random too, so the papers judged so far, taken in that order, are a random sample (within strata, with `--strata`), provided that the decision to stop does not depend on what was found.

### Finite-sample bias of PPI++
Although $`\hat{\theta}`$ is strictly unbiased for any *fixed* $`\lambda`$, estimating $`\hat{\lambda}`$ from the same labelled sample $`L`$ introduces an $`O(1/n)`$ finite-sample bias:
- When $`\sum y_i \in \{0, n\}`$, $`\hat{\lambda} = 0`$ and the estimate stays at $`0`$ or $`1`$ instead of pulling toward $`\bar{f}_U`$.
- Even when $`0 < \sum y_i < n`$, correlation between $`\hat{\lambda}`$ and $`(\bar{f}_U - \bar{f}_L)`$ produces a small negative bias for rare items ($`\pi < 0.5`$), a symmetric positive bias for near-universal items ($`\pi > 0.5`$), and near-zero bias around $`\pi \approx 0.5`$.

In the coverage simulation ([ppi_coverage.md](ppi_coverage.md)), this bias is roughly $`\pm 0.015`$ at $`n = 25`$, halves each time $`n`$ doubles, and is $`\le 0.005`$ from $`n = 100`$.

### A tool that agrees little with the reference
That PPI++ is never less efficient than the judged sample alone holds for large $`n`$. With few judged papers, $`\hat{\lambda}`$ is itself uncertain, and that costs more than a weak tool gives back. For normal data and many unjudged papers, PPI++ (with $`\hat{\lambda}`$ from the same sample, as here) has the smaller variance only if the correlation $`\rho`$ of tool and reference satisfies (Mani et al., 2026, Corollary 4.1)

```math
|\rho| > \frac{1}{\sqrt{n - 2}},
```

that is 0.14 for $`n = 50`$ and 0.07 for $`n = 200`$. Their second point is that an interval which takes $`\hat{\lambda}`$ as known is always narrower than that of the sample alone, also when it should be wider.

For 0/1 values the limit is only a rough guide. A simulation with `ppi_mean` (168 settings: rates 0.05 to 0.9; six tools, from $`Se = 0.95`$, $`Sp = 0.98`$ to one that is right no more often than chance; $`n`$ 25 to 200, $`N = 2000`$; 10,000 samples each) gives, against the judged sample alone with its Wilson interval:

| $`\lvert\rho\rvert\sqrt{n - 2}`$ | Settings | Mean squared error, median ratio (lowest to highest) | Mean width, mean ratio (lowest to highest) | Lowest coverage of the 95% interval |
|---|---|---|---|---|
| under 0.5 | 53 | 1.01 (1.00 to 1.03) | 1.10 (0.97 to 1.25) | 0.952 |
| 0.5 to 1 | 14 | 1.00 (0.98 to 1.01) | 1.10 (1.00 to 1.23) | 0.951 |
| 1 to 2 | 14 | 0.98 (0.88 to 0.99) | 1.06 (0.92 to 1.12) | 0.952 |
| 2 to 4 | 29 | 0.79 (0.45 to 0.98) | 1.01 (0.81 to 1.15) | 0.950 |
| 4 or more | 58 | 0.48 (0.16 to 0.92) | 0.79 (0.51 to 1.02) | 0.951 |

So the estimate itself loses at most a few percent with a tool of almost no agreement, since $`\hat{\lambda}`$ is kept at 0 or above. The interval costs more: the term $`2/n^2`$ makes up for it being too narrow, and with 25 judged papers it was up to 25% wider than Wilson's, with 200 up to 7%. A `lambda` near 0 and a `gain` near or below 1 show that the tool added nothing for this item; the judged sample's own rate and interval are then as good or better. Decide before looking at the rates which of the two to report: always taking the narrower one can bring the coverage below 95%.

### Tried and left out: a Bayesian estimate from the 2 x 2 table
Kim & Steele (2026) write the rate as $`\theta = \Pr(f = 1)\Pr(y = 1 \mid f = 1) + \Pr(f = 0)\Pr(y = 1 \mid f = 0)`$, give each of the three shares a Beta distribution and draw from them. It is simple and was tried in place of the interval above, with 1,500 draws, in 120 settings (rates 0.02 to 0.9; four tools; $`n`$ 10 to 200; 600 samples each, so a coverage is known to about $`\pm 0.02`$):

| | Mean width, against `ppi_mean` | Coverage under 0.93 | Lowest coverage |
|---|---|---|---|
| `ppi_mean` | 1 | in 0 of 120 | 0.940 |
| Beta(1, 1) priors | 0.93 | in 35 | 0.50 (rate 0.02, $`n = 10`$) |
| Beta(0.5, 0.5) priors | 0.86 | in 8 | 0.84 (rate 0.02, $`n = 10`$) |

The narrower intervals miss the rate of rare items when few papers are judged.

- *Why the prior matters*: priors that look neutral for each share are not neutral for $`\theta`$. When both conditional shares are near 0, Beta(1, 1) priors give $`\theta`$ a density that rises in proportion to $`\theta`$, so they say that rates near 0 are unlikely and pull the estimate up; with Beta(0.5, 0.5) priors the density is about flat there.
- *Coverage*: it was also computed over all possible samples, without random numbers, for many unjudged papers, in 390 settings drawn at random (rates 0.015 to 0.985; $`Se`$ 0.5 to 1, $`Sp`$ 0.7 to 1). It was under 0.93 in 167 settings with Beta(1, 1) and in 31 with Beta(0.5, 0.5), all of these with 10 or 20 judged papers (lowest 0.84); in the 170 settings with 50 or 100 the lowest was 0.933. With `ppi_mean` the lowest was 0.945.
- *What would be gained*: from 50 judged papers on, Beta(0.5, 0.5) priors are a sound choice, and the interval is narrower, but by less than 2 percentage points on each side with 50 judged papers and less than 1 with 100 (rates 0.05 to 0.5; $`Se`$ / $`Sp`$ 0.95 / 0.98 and 0.80 / 0.95). Mean half-widths with 0.95 / 0.98:

  | Rate | 50 judged: `ppi_mean` | Beta(0.5, 0.5) | 100 judged: `ppi_mean` | Beta(0.5, 0.5) |
  |---|---|---|---|---|
  | 0.05 | 0.052 | 0.040 | 0.036 | 0.026 |
  | 0.1 | 0.066 | 0.047 | 0.039 | 0.031 |
  | 0.3 | 0.072 | 0.057 | 0.043 | 0.037 |
  | 0.5 | 0.074 | 0.061 | 0.045 | 0.040 |

- *What would be lost*: the coverage with few judged papers, and one method for everything. Strata, clusters, scores and pairs of items would each need a model, and a check, of their own.

So it is not used. A Bayesian model could do more where PPI++ gives no rate: with only a few judged papers in each of many years or journals, a hierarchical model could let the groups borrow from each other. This was not tried.

### Tried and left out: the bootstrap
For small samples the bootstrap is often the first idea, and for PPI there is one: PPBoot (Zrnic, 2024) draws the judged and the unjudged papers again with replacement and takes the interval from the quantiles of the estimates. It avoids the normal approximation, but it does not help with rare disagreements, because it can only draw what is in the sample:

- *No disagreement among the judged papers*: no bootstrap sample has one either. At $`\hat{\lambda} = 1`$ all of them have the same net error of 0, and the judged papers add no width at all, as with $`\widehat{V}_0`$.
- *One disagreement*: the width is not 0, but the bootstrap samples have this disagreement 0 to 3 times or so, and never one in the other direction. The variance is again about that of $`\widehat{V}_0`$, $`1/n^2`$.
- *The Bayesian bootstrap* (Rubin, 1981) gives the judged papers random weights in place of whole numbers of copies. A kind of paper that is not in the sample has the weight 0 here too.

Both were tried in place of the interval above, with $`\hat{\lambda}`$ estimated again in each of 1,000 bootstrap samples, in 120 settings (rates 0.02 to 0.9; $`Se`$ / $`Sp`$ 0.99 / 0.99, 0.95 / 0.98, 0.80 / 0.95 and 0.60 / 0.90; $`n`$ 10 to 200; many unjudged papers; 2,000 samples each):

| | Mean width, against `ppi_mean` | Coverage under 0.93 | Lowest coverage | Lowest with $`n \ge 50`$ |
|---|---|---|---|---|
| `ppi_mean` | 1 | in 0 of 120 | 0.95 | 0.95 |
| without the term $`2/n^2`$ | 0.56 | in 100 | 0.02 | 0.48 |
| bootstrap, quantiles | 0.63 | in 86 | 0.18 | 0.54 |
| Bayesian bootstrap, quantiles | 0.59 | in 99 | 0.16 | 0.51 |

So the bootstrap is no remedy here: what is missing is information that the sample does not have, not a better approximation of its distribution.

### Tried and left out: the variance of the judged papers in $`\hat{\lambda}`$
PPI++ for a rate or a mean has the form of the regression estimate in double sampling (Cochran, 1977, section 12.6), $`\bar{y}_L + b\,(\bar{f}_{L \cup U} - \bar{f}_L)`$, with $`b = \hat{\lambda}(n + N)/N`$ when $`\hat{\lambda}`$ is within its limits: the tool's value is the cheap measurement of all papers, the judgement the costly one of some. Mozer (2026) shows this kinship for the estimate of a mean: PPI is the difference estimator of survey sampling, and PPI++ has the form of its generalized regression estimator. The variances given there are those of PPI ($`\lambda = 1`$); intervals with an estimated $`\hat{\lambda}`$ and few judged papers are not treated. With the variance of the tool's values from the judged papers alone in place of that from all papers, $`\hat{\lambda}`$ is the coefficient of the regression estimate of Cochran (1977, chapter 7), without bias for $`0/1`$ values as long as the judged papers have both values of the tool. It was compared with the $`\hat{\lambda}`$ of PPI++, both with the term $`2/n^2`$, in 720 settings computed over all possible samples, without random numbers ($`n`$ 20 to 160; many unjudged papers; rates 0.02 to 0.98; good and poor tools), and on simulated scores, strata and pairs of items:

| Variance in $`\hat{\lambda}`$ | Root mean squared error, against PPI++: mean (5% to 95% of the settings) | Mean width, against PPI++ | Lowest coverage |
|---|---|---|---|
| all papers (PPI++, used) | 1 | 1 | 0.938 |
| judged papers | 0.98 (0.87 to 1.08) | 1.00 | 0.913 |
| mean of the two | 0.98 (0.92 to 1.01) | 1.00 | 0.936 |

It helps with an accurate tool and hurts with a poor one, or when the tool has the item in only a few judged papers: then the coefficient itself rests on these few. The interval is not narrower, and none of the three allows a smaller term: with $`1.5/n^2`$ the lowest coverage was 0.91, 0.85 and 0.91, with $`1/n^2`$ 0.86, 0.78 and 0.85. So the $`\hat{\lambda}`$ of the PPI++ paper is kept.

### Stratified PPI++ (`ppi_stratified`, `--strata`)
When judged papers were sampled independently within strata $`h = 1, \dots, H`$ (for example, equal numbers per publication year) with different sampling fractions, pooling them in `ppi_mean` would weight each stratum by its judged share rather than its corpus share. With `--strata COLUMN`:
- Empty strata (all papers unread, $`n_h + N_h = 0`$) have weight $`0`$ and are dropped. If only one stratum remains (for example, inside a `--by` subgroup that matches the stratification column), `ppi_mean` is called directly.
- Every remaining stratum must have $`n_h \ge \text{MIN\_LABELLED} = 10`$; otherwise no stratified PPI++ rate is returned.
- Each stratum is corrected by its own judged papers, with one $`\hat{\lambda}`$ for all strata, and the strata are combined with corpus-share weights $`W_h = (n_h + N_h) / \sum_{j=1}^H (n_j + N_j)`$:

```math
\hat{\theta}_h = \hat{\lambda}\,\bar{f}_{U,h} + \frac{1}{n_h}\sum_{i \in L_h}(y_i - \hat{\lambda} f_i), \qquad \hat{\theta}_{\text{strat}} = \mathrm{clip}_{[0, 1]}\!\left(\sum_{h=1}^H W_h\,\hat{\theta}_h\right),
```

```math
\widehat{V}_{\text{strat}} = \sum_{h=1}^H W_h^2 \left(\hat{\lambda}^2 \frac{\widehat{\mathrm{Var}}_{U_h}(f)}{N_h} + \frac{\widehat{\mathrm{Var}}_{L_h}(y - \hat{\lambda} f)}{n_h}\right) + 2\sum_{h=1}^H \frac{W_h^3}{n_h^2} + \frac{1}{M}\sum_{h=1}^H W_h\,(\hat{\theta}_h - \hat{\theta})^2,
```

```math
\text{CI}_{95\%} = \mathrm{clip}_{[0,1]}\!\bigl(\hat{\theta}_{\text{strat}} \pm z\sqrt{\widehat{V}_{\text{strat}}}\bigr),
```

  with $`M = \sum_h (n_h + N_h)`$ papers in all and $`\hat{\theta} = \sum_h W_h\,\hat{\theta}_h`$ before clipping.

  The common weight minimises the variance of the weighted mean:

```math
\hat{\lambda} = \mathrm{clip}_{[0, 1]}\!\left(\frac{\sum_h W_h^2\,\widehat{\mathrm{Cov}}_{L_h}(y, f) / n_h}{\sum_h W_h^2\,(1/n_h + 1/N_h)\,\widehat{\mathrm{Var}}_{L_h \cup U_h}(f)}\right)
```

(For scores the upper limit is that of Section "Scores in place of 0/1 values", not $`1`$.)

  (strata with $`N_h = 0`$ are left out of the sums and keep their sample rate). With $`H = 1`$ all of this is `ppi_mean`.

*A warning when `--strata` is missing* (`uneven`): papers drawn by year but given without `--strata year` make the rate of all papers together wrong, and nothing in the files says how they were drawn. So for each `--by` column the judged papers $`k_g`$ of the $`m_g`$ papers in a group are compared with the share $`s = \sum_g k_g / \sum_g m_g`$ by $`\sum_g (k_g - m_g s)^2 / (m_g s(1 - s))`$, which is about chi-square distributed with (groups $`- 1`$) degrees of freedom for a simple random sample. This holds only when a few papers are expected in each group: one judged paper from a group of one paper would already exceed the limit. So groups are put together, from the largest on, until 5 judged and 5 other papers are expected in each (`MIN_EXPECTED`, the usual rule for this test); with fewer than two groups left nothing is compared. Papers without an answer of the tool are not counted, since none of them can be judged. Above the 99.9% point (by the approximation of Wilson and Hilferty, 1931) there is a warning. The estimates do not change.

**MethodTrace finite-sample adjustments for stratified PPI++:**
- *Small-sample term that does not grow with the number of strata*: a term of $`2/n_h^2`$ in every stratum adds up to $`2\sum_h W_h^2/n_h^2`$, which is $`2H/n^2`$ for $`n`$ judged papers in $`H`$ equal strata: the same $`n`$ papers would be charged $`H`$ times for the same uncertainty. The idea of the term is about two more disagreements in the whole sample. One that falls in stratum $`h`$ moves the estimate by $`W_h/n_h`$ and so adds $`(W_h/n_h)^2`$ to the variance; two of them, falling in the strata in proportion to $`W_h`$, add $`2\sum_h W_h (W_h/n_h)^2`$. This is exactly $`2/n^2`$ when the judged papers are spread as the papers are ($`n_h = W_h n`$), whatever $`H`$ is, and more when a large stratum has few judged papers. It is never less than the term of one sample: with $`x_h = W_h / n_h`$ and the weights $`W_h`$, Jensen's inequality gives

```math
2\sum_h W_h\,x_h^2 \;\ge\; 2\Bigl(\sum_h W_h\,x_h\Bigr)^2 = \frac{2}{n_w^2} \;\ge\; \frac{2}{n^2}, \qquad n_w = \frac{1}{\sum_h W_h^2 / n_h},
```

  where $`n_w`$ is Kish's effective number of judged papers. All are equal only when the judged papers are spread as the papers are. The term is $`1 + \mathrm{CV}^2`$ times $`2/n_w^2`$, with $`\mathrm{CV}`$ the coefficient of variation of the $`x_h`$ (weighted by $`W_h`$). This is about the size of the term, not a proof of the coverage.
- *The same idea for proportions*: Price and Bonett (2004) add four made-up observations to a weighted sum of $`k`$ proportions, $`4/k`$ to each whatever its weight, so that their number does not grow with $`k`$ either. To first order that is a term of $`(2/k)\sum_h W_h^2/n_h^2`$ where nothing has been found. It equals the one above when all $`W_h`$ are the same or the judged papers are spread as the papers are; otherwise the one above gives more to the large strata.
- *Going through all samples*, with two strata of 10 or 20 judged papers each and many unjudged ones (24 settings), the lowest coverage found was 0.93 for usable tools (the item is really there in at least 70% of the papers in which the tool finds it, and in at most 10% of the others), 0.91 for any tool that is not worse than chance, and 0.89 for a tool that is right in one stratum and the wrong way round in the other. An exact interval made from the one here (10 judged papers in each; 3 settings) had 0.95 where the one here had 0.93 to 0.94, and a mean width of 0.84 to 1.00 times as large.
- *One $`\hat{\lambda}`$ for all strata*: the finite-sample bias above comes from estimating $`\hat{\lambda}`$ on few judged papers. With a $`\hat{\lambda}_h`$ for each stratum it has the order of $`1/n_h`$, often the same sign in every stratum, and does not average out, while the standard error shrinks as strata are added. With a term of $`2/n_h^2`$ per stratum this bias is hidden by the width; with the smaller term alone, and $`\hat{\lambda}_h`$ per stratum, coverage fell to 4% in the worst setting of a first simulation (15 strata; 960 settings). The common $`\hat{\lambda}`$ is estimated from all judged papers, so its bias shrinks as strata are added. It leaves the estimator valid when the tool's error differs between strata, since the rectifier $`y - \hat{\lambda} f`$ is still averaged within each stratum; the price is efficiency, if the best weights of the strata differ much.
- *The same choice in survey sampling*: Cochran (1977, sections 7.9 to 7.11) calls the two the separate and the combined regression estimate, and gives the same warning: the biases of order $`1/n_h`$ may have one sign in all strata, so with few papers in each the combined one is safer. The common $`\hat{\lambda}`$ has the form of the combined coefficient when the same share of papers was judged in every stratum or few were judged in all; it takes the variance of the tool from all papers, not from the judged ones. That difference is where the bias comes from with $`0/1`$ values: for many unjudged papers it is $`\lambda_h(2p_h - 1)/n_h`$, with $`p_h`$ the share of papers in which the tool has the item, while the regression of one $`0/1`$ value on another is a straight line and gives none as long as the judged papers have both values. It has one sign when the item is rare (or common) in all strata. For $`H`$ equal strata, the bias over the standard error grows as $`\sqrt{H / n_h}`$ with a $`\hat{\lambda}_h`$ for each. In a simulation with 20 judged papers per stratum and a rare item it was 0.5, 1.1 and 2.1 with 1, 5 and 20 strata, and 0.5, 0.3 and 0.2 with the common $`\hat{\lambda}`$; with 20 strata the coverage was 0.31 and 0.96.
- *Unclipped stratum averaging*: the strata's estimates are averaged unclipped and clipped only once at the total. Clipping each small stratum first would truncate negative errors at $`0`$ (or positive errors at $`1`$) without truncating errors of the opposite sign, creating cumulative boundary bias across many strata.
- *The sample's own rate* (`sample_rate`) is weighted in the same way, $`\sum_h W_h\,\bar{y}_{L_h}`$; it is not the plain share of the judged papers. Wilson's interval is for one sample, so here the sample alone has the normal interval with the same small-sample term as PPI++, and `gain` compares with that. With few judged papers it makes PPI++ look somewhat better than it is, as described above.
- *The strata's shares are estimates too* (the last term): the rate is that of the literature the papers are a sample of, and another sample of $`M`$ papers would fill the strata in other shares. With multinomial counts $`M_h`$ and $`W_h = M_h / M`$, $`\mathrm{Var}(\sum_h W_h\theta_h) = \sum_h W_h(\theta_h - \theta)^2 / M`$. It is $`0`$ when all strata have the same rate, and at most $`1/(4M)`$. Survey sampling has the same term in "double sampling for stratification", where the strata's shares are estimated from a large first sample (Cochran, 1977, section 12.2, who names Neyman, 1938, as the first; equation 12.24' for the estimate). For the judged papers alone, the variance here is his, for a literature much larger than the table, plus the small-sample term. The stratified PPI++ of Fisch et al. (2024), who give each stratum its own $`\hat{\lambda}_h`$, takes the shares as known constants. It matters when the rates differ much and a good part of the papers is judged, since the other terms are then small. In a simulation over 2,560 settings ($`H`$ 2 to 15; $`n_h`$ 10 to 100; about 100 or 1,000 unjudged papers per stratum; equal, uneven, one large stratum, one judged four times as much; tools as below; the number of papers in each stratum drawn anew for each of the 2,000 samples), the lowest coverage for the rates was:

  | Rates of the strata | Without the term | With it | Mean width, with / without |
  |---|---|---|---|
  | the same | 0.937 | 0.938 | 1.00 |
  | rising from 0.05 to 0.80 | 0.828 | 0.939 | 1.06 |
  | 0.05 and 0.95 in turn | 0.657 | 0.940 | 1.27 |

  With it the lowest was 0.93 for the share with both items, 0.94 for the conditional shares and 0.94 for the differences of two groups (without it 0.69, 0.94 and 0.77). When the sizes of the strata were set and not found (say 200 papers taken from each year), the shares do not vary and the interval is a little wider than it needs to be.
- *How well it works*: a simulation over 3,072 settings ($`H`$ 2 to 15; $`n_h`$ 10 to 40; about 100 or 2,000 unjudged papers per stratum; equal strata, uneven strata, one large stratum, one stratum judged four times as much; rates equal or rising over the strata; the tool good, poor, or different between strata; 2,000 samples each). The numbers of papers in the strata were fixed there, and the intervals had no term for the shares, which can only widen them. For the rates (table), the interval was also never wider on average than that of the judged sample alone. The standard error of the estimate was up to 1.4 times that with a $`\hat{\lambda}_h`$ per stratum, in settings where the tool is much worse in one stratum. For the co-occurrence measures and the group differences computed with the same strata the lowest coverage was 0.93 (share with both), 0.94 (conditional shares), 0.94 ($`\phi`$) and 0.94 (differences). The form was chosen with simulations of this kind, so they are not an independent check of it.

  | Strata | Lowest coverage, term per stratum and $`\hat{\lambda}_h`$ | Lowest coverage, this method | Mean width, this method / the other |
  |---|---|---|---|
  | 2 | 0.955 | 0.945 | 0.91 |
  | 5 | 0.961 | 0.946 | 0.76 |
  | 10 | 0.957 | 0.938 | 0.68 |
  | 15 | 0.921 | 0.938 | 0.65 |

### Group differences with PPI++ (`ppi_difference`, `differences_ppi.csv`)
With `--reference` and `--by`, each group $`g \ge 1`$ is compared with the first group $`g = 0`$. Each group has its own estimate (`ppi_mean`, or `ppi_stratified` with `--strata`) from its own judged and unjudged papers. The groups have no paper in common, so the variances add:

```math
\hat{\Delta}_g = \hat{\theta}_g^{\text{raw}} - \hat{\theta}_0^{\text{raw}}, \qquad \text{CI}_{95\%} = \mathrm{clip}_{[-1,1]}\!\Bigl(\hat{\Delta}_g \pm z\sqrt{\widehat{V}_g + \widehat{V}_0}\Bigr).
```

- The unclipped estimates are used, as for strata; when a group's rate was clipped, the difference can differ from that of the two rates shown (noted).
- Each $`\widehat{V}`$ has its own small-sample term. A group with fewer than `MIN_LABELLED` judged papers gives no difference; the note names it.
- *Earlier work*: the difference of two rates, each from a double sample, has been studied for its own sake. Qiu, Poon, and Tang (2016) compare 13 intervals, with errors of both kinds that may differ between the groups, as here. With 10 judged papers of 20 in each group the plain Wald interval held the difference in less than 94% of the samples in every setting; intervals made from one good interval per group (such as Agresti-Coull) did well from 10 to 200 judged papers. Lee (2010) assumes that the false-positive rate is the same in both groups and that there are no false negatives.
- Nothing is assumed about the tool's error being the same in the groups, unlike `differences.csv` (Section 4): if the tool misses more in older papers, each group's own judged papers correct for it. The price is width: every group needs enough judged papers of its own.
- In a simulation over 120 settings (10 to 150 judged and 100 or 1,500 unjudged papers per group; rates 0.03 to 0.97; the tool's error equal or different in the two groups; 1,500 samples each) the 95% interval held the true difference in 99% of the samples on average and in no setting in less than 94.8% (with few judged papers it is wider than it needs to be).

### Rates among the eligible papers (`ppi_among`, `--eligible`)
When only some of the papers are eligible, and only a person can say which, the rate is a ratio of two shares of *all* papers. With $`E_i`$ for "eligible" and $`Y_i`$ for "has the item":

```math
R = \frac{\theta_{EY}}{\theta_E}, \qquad \theta_{EY} = P(E = 1, Y = 1), \quad \theta_E = P(E = 1).
```

The judged papers are a random sample of all papers, also of those a filter left out. The number of eligible ones among them is random, which a rate computed from them as if it had been fixed would ignore, and with strata the shares of eligible papers differ.

- *Estimate*: both shares are PPI++ (stratified) estimates, from the tool's $`f_E`$ and $`f_E f_Y`$. Without a column on eligibility for all papers, $`f_E = 1`$ for each; then $`\hat{\theta}_E`$ comes from the judged papers alone, and the tool's $`f_Y`$ still helps the numerator.
- *One weight*: both shares have the same $`\hat{\lambda}`$, the one that makes the variance of the ratio smallest. It is the weight of PPI++ for the values $`E_iY_i - \hat{R}_0 E_i`$, with $`\hat{R}_0`$ from the judged papers alone. It is at most 1 when $`f_E`$ differs between papers. The values $`f_Ef_Y - \hat{R}_0 f_E`$ can lie in a band narrower than 1 (nearly all eligible papers have the item and the tool finds it in all), and the [limit for scores](#scores-in-place-of-01-values) would then be above 1; but $`f_E`$ has the same weight, and a weight above 1 makes the share of eligible papers, the divisor, uncertain. A weight for each share, as for co-occurrence below, makes each of them precise but not their ratio: in a simulation the interval was up to 1.5 times as wide as with one weight, and wider than that of the judged papers alone in 58% of the samples (35% with one weight, and there by 16% at most).
- *Interval*: Fieller's, from the covariance matrix of the two shares, with the small-sample term $`2/n^2`$ for each variance and $`1/n^2`$ for the covariance. With strata, the covariance matrix has the part for the strata's shares, as for co-occurrence below.
- *Papers without a value*: the item of a paper that is not eligible is not needed ($`E_iY_i = 0`$ whatever it is). An eligible paper with `unclear` for the item is represented by the other eligible judged papers of its stratum, so that it does not lower $`\hat{\theta}_E`$. The item was then seen on only $`k`$ of the $`e`$ eligible papers among the $`m`$ judged ones: a sample of a sample, as in double sampling. So the covariance matrix over all $`m`$ papers gets the part

  ```math
  \left(\frac{e}{m}\right)^2 S_{\text{eligible}} \left(\frac{1}{k} - \frac{1}{e}\right),
  ```

  with $`S_{\text{eligible}}`$ the covariance matrix among the $`k`$ papers, and the small-sample term is $`2/m^2 \cdot (e/k)^2`$: relative to $`\hat{\theta}_E`$ that is $`2/k^2`$, as for a rate from $`k`$ papers. Without this part the papers that are not eligible, for which nothing is unclear, would hide how few answers there are. A paper with `unclear` for eligibility counts as not judged.
- *Too few papers*: no rate with fewer than `MIN_LABELLED` judged papers in a stratum or `MIN_LABELLED` eligible ones in all, or when a stratum has eligible papers but no value for the item on any. An eligible paper without a value for the item (`unclear`, `n/a` or empty) counts in neither number.
- *Sample alone*: `sample_rate` is the same ratio with $`\lambda = 0`$; without strata its interval is Wilson's among the eligible judged papers, with strata Fieller's as above.
- *Differences between groups* are those of the groups' ratios, with the variances (delta method) added.

In a simulation over 786 settings (30 to 400 judged and 300 to 5,000 other papers; 10% to 97% eligible; true rates 0.02 to 0.98; a filter that is absent, good or poor; a tool that is perfect, good or poor; no strata, the filter as strata, or four years; no or 10% of the eligible judged papers `unclear`; 1,500 samples each) the 95% interval held the true rate in 97.5% of the samples in the median setting, in 94.0% or more in 99% of the settings, and in 93.5% in the lowest. The lowest for the judged papers alone was 93.1%. The interval was on average 7% narrower than theirs. In 24 more settings with 60% of the eligible judged papers `unclear` (60 or 200 judged papers, 30% or 70% eligible; 4,000 samples each) the lowest was 95.6%; without the part for such papers it would be 84.3%.

### Means of numbers (`ppi_number`, `--numbers`)
A number that papers report, such as $`I^2`$, is compared by its mean among the papers that give one. The tool can be wrong in the number, and in whether there is one. With $`E_i = 1`$ when the paper gives a number $`Y_i`$, the mean is a ratio of two means over *all* papers, as for the eligible papers above:

```math
\mu = \frac{E[E\,Y]}{E[E]}.
```

The estimate and the common weight $`\hat{\lambda}`$ are those of `ppi_among`, on a scale from 0 (the smallest value seen) to 1 (the largest). This changes nothing but the unit. The limit of $`\hat{\lambda}`$ is also theirs: 1 when the tool finds no number in some of the papers, and that for scores when it finds one in all. So a tool whose numbers lie closer together than the right ones is used less than it could be in the first case, but the estimate stays sound: without this limit, with numbers all near the mean, up to 35% of the samples in a setting had no interval. Four more things differ:

- *The small-sample term.* For $`0/1`$ values, $`2/n^2`$ stands for two more papers on which the tool and the reference disagree, and a disagreement is always 1. For numbers it can have any size. Here it counts as large as the difference between two papers' numbers usually is: the term is $`2 s^2 / n^2`$, where $`s^2`$ is the mean of $`(x_i - x_j)^2`$ over the pairs of judged papers with different values. For $`0/1`$ values $`s^2 = 1`$, so it is the same term. The tool's numbers count for $`s^2`$ only when all judged numbers are equal. Otherwise one number that the tool misread by far (a sample size taken for a percentage), on any paper, would widen the interval without limit; so $`\hat{\lambda}`$ goes to 0 and the interval is about that of the judged papers alone. For the denominator the term counts a paper wrongly taken as one with a number, with a number like the judged papers' mean (weighted, with strata).
- *The interval* is Fieller's with the $`t`$ quantile for (judged papers with a number $`- 1`$) degrees of freedom. Without strata the judged papers alone have the usual $`t`$ interval of a mean. With strata theirs comes from the variance of the same ratio at $`\lambda = 0`$, with the small-sample term and the part for the strata's shares.
- *No limits.* A rate is kept within 0 and 1. A mean is not kept within the numbers seen: after the correction it can lie below the smallest one, and so can its interval. The interval of a number such as $`I^2`$ can therefore reach below 0 or above 100, like the usual $`t`$ interval of a mean.
- *Too few papers*: no interval when the share of papers with a number is not clearly above 0 (Fieller's interval then has no end), or when all numbers, the judged ones and the tool's, are equal (nothing shows how far off a wrong one would be), and no mean with fewer than `MIN_LABELLED` judged papers in a stratum, or `MIN_LABELLED` with a number in all.

Why the term is needed: when a tool is nearly always right, 20 or 30 judged papers often show none of its errors. If these errors all go the same way (a cut-off taken for the result, high values missed), the mean is off, and nothing in the sample says so.

In a simulation over 640 settings (20 to 160 judged and 200 or 1,000 unjudged papers; 60% or 95% of the papers with a number; four shapes of numbers, one with many zeros and one with most values near both ends; a tool that is right, or wrong in 3% to 30% of the numbers, also always too low or too high, or misses only high numbers; 1,200 samples each) the 95% interval held the true mean in 96.8% of the samples in the median setting, in 94% or more in 97% of the settings, and in 92.4% in the lowest. The lowest for the judged papers alone was 90.7%. With 1,000 unjudged papers and 40 judged ones the interval was about 0.56 times as wide as theirs with a tool that is right, 0.65 times with 3% wrong numbers and 0.87 times with 30%; with 20 judged papers and 30% wrong numbers there was no gain.

*What it is not for*: with a few very large values (sample sizes, costs) the mean of a small sample is far from normal. In a simulation with log-normal numbers (sd of the logarithm 1) and 300 unjudged papers, the interval of 20 judged papers alone held the true mean in about 86% of the samples, and with 100 judged papers that of PPI++ in 89% to 92%. This is a limit of the mean, not of the tool.

The difference between two groups (`ppi_number_difference`) adds the variances, with the $`t`$ quantile of the group with fewer judged numbers.

`share_with_number` in `means_ppi.csv` is the share of the papers that give the number, $`E[E]`$, as a PPI++ rate of its own (`ppi_mean`, `ppi_stratified` with strata): with its own $`\hat{\lambda}`$, the best one for this share and not for the mean.

### How well a filter found the eligible papers (`screening`, `screening.csv`)
With $`M_1`$ papers kept by the filter and $`M_0`$ left out, $`n_1`$ and $`n_0`$ of them judged and $`k_1`$ and $`k_0`$ of these eligible:

- *Shares* $`\hat{p}_1 = k_1/n_1`$ and $`\hat{p}_0 = k_0/n_0`$ (`kept_eligible`, `left_out_eligible`) have **Clopper-Pearson** intervals $`[l, u]`$. They are never too narrow, also for the rare eligible papers among those left out, where Wilson's can be.
- *Papers missed* (`missed`): $`k_0 + (M_0 - n_0)\hat{p}_0`$, with the ends of the interval of $`p_0`$ in its place. The judged papers are known.
- *Share found* (`found`): $`M_1\hat{p}_1 / (M_1\hat{p}_1 + M_0\hat{p}_0)`$. The interval holds each $`x`$ for which $`0`$ is in the interval of $`(1-x)M_1p_1 - xM_0p_0`$, made from $`[l_1, u_1]`$ and $`[l_0, u_0]`$ (MOVER; Zou and Donner, 2008). In a simulation over 467 settings it held the true share in 93.2% or more of the samples (median 98.8%); with Wilson's intervals in their place it was 84% in the lowest.

Each part must be a random sample of its own, so there are no values when one of them is spread over more than one stratum of `--strata`: its papers may then have been judged with different chances. With the filter's result as the strata, or without `--strata`, each part is in one stratum. There are no values either with fewer than `MIN_LABELLED` judged papers in one part.

### Cluster-Robust PPI++ (`ppi_cluster`, `--cluster`)
Papers of one journal resemble each other: a journal may ask every author for a statement, or its layout may hide one from the tool. With `--cluster COLUMN` (e.g. the journal), `rates_ppi.csv` and `differences_ppi.csv` get a second estimate in the `cluster_` columns, by Cluster-Robust PPI++ (Broska & Howes, 2026).

**When to use it.** It depends on what the rate is about:

| Statement about | Columns |
|---|---|
| the papers in the table (a random sample of them judged) | `ppi_` |
| the broader literature, of which the table's journals are some | `cluster_` |

In the first case the random draw of the judged papers makes the plain interval right, however alike the papers of a journal are. In the second, other journals could have been in the table, and more papers from the same journals tell little about them.

**Method.** The estimator is that of PPI++. With clusters $`g = 1, \dots, G`$, its error is written as a sum over the clusters, which may hold judged papers ($`L_g`$), unjudged ones ($`U_g`$) or both:

```math
\varepsilon_g = \frac{1}{n}\sum_{i \in L_g}(y_i - \hat{\theta}), \qquad
Z_g = \frac{1}{n}\sum_{i \in L_g}(f_i - \bar{f}_{L \cup U}) - \frac{1}{N}\sum_{j \in U_g}(f_j - \bar{f}_{L \cup U}),
```

```math
\hat{\lambda} = \mathrm{clip}_{[0, 1]}\!\left(\frac{\sum_g \varepsilon_g Z_g}{\sum_g Z_g^2}\right), \qquad
\widehat{V}_0 = \sum_{g=1}^G (\varepsilon_g - \hat{\lambda} Z_g)^2.
```

(For scores the upper limit is that of Section "Scores in place of 0/1 values", not $`1`$.) $`\hat{\lambda}`$ is computed with $`\hat{\theta} = \bar{y}_L`$, the rate of the judged papers, which is $`\hat{\theta}`$ at $`\lambda = 0`$.

These are equations 6, 7, 9 and 12 of the paper (there without the factor $`1/n`$), but for $`\hat{\theta}`$ in $`\hat{\lambda}`$, where the paper recommends the one at $`\lambda = 1`$ (see *Rate for the weight* below). Within a cluster the papers may depend on each other in any way; only the clusters are taken as independent. The best weight differs from that of plain PPI++, so `cluster_rate` can differ a little from `ppi_rate`.

*Check against the authors' package* (`ppi_py`, github.com/Michael-Howes/ppi_py, November 2026; made-up data, without the adjustments below): the package takes $`y_i`$ and $`f_i`$ from the means of the judged and of the unjudged papers, not from $`\hat{\theta}`$ and $`\bar{f}_{L \cup U}`$ as the paper's equations and MethodTrace do. With its centring, the equations as we compute them give the same rate and interval as the package. With the paper's, they differ a little in small samples: by up to 0.024 in the rate and 11% in the width with 100 to 200 judged papers (half of the samples by less than 0.0004 and 0.4%), and by less than 0.0002 and 0.1% with 3,000.

**MethodTrace adjustments, not in the paper** (which names the missing small-sample correction as a limit):

```math
\widehat{V} = \frac{G}{G - 1}\,\widehat{V}_0 + \frac{2}{n\,G_L}, \qquad \text{CI}_{95\%} = \mathrm{clip}_{[0,1]}\!\bigl(\hat{\theta} \pm t_{0.975,\,G_{\text{eff}} - 1}\sqrt{\widehat{V}}\bigr).
```

- *Rate for the weight*: every $`\varepsilon_i`$ of a judged paper has $`-\hat{\theta}`$ in it, and every $`z_i`$ has $`-\bar{f}_{L \cup U}`$. When the tool finds more in the papers not judged than in the judged ones, $`\hat{\theta}`$ at a large $`\lambda`$ lies far above the judged papers' rate, and all judged papers get the same wrong part in both. Their product then grows with $`\lambda`$, so $`\hat{\lambda}`$ gets large without any relation between tool and person. At 0/1 values the limit of 1 holds it, but numbers that the tool has close together allow a large $`\hat{\lambda}`$, and the mean could lie outside of all numbers. With $`\bar{y}_L`$ this does not happen, as in plain PPI++ and in the authors' package, which both take the judged papers' own mean. In random samples the two choices hardly differ: in a simulation with 25 to 60 journals, 40 to 100 judged papers, and 0/1 values, scores and numbers (24 settings, 960 or 1,560 samples each), the coverage differed by at most 0.006 and the width by 0.3%. The root mean squared error was up to 4% larger with a good tool, and up to 3% smaller with a useless one. (The other simulations in this section were run with the rate at $`\lambda = 1`$.)
- *Effective number of clusters*: $`G_{\text{eff}} = (\sum_g m_g)^2 / \sum_g m_g^2`$ for clusters of $`m_g`$ papers: $`G`$ when all are equal, near 1 when one journal has most papers. It is computed for all papers and for the judged ones ($`G_L`$), and the smaller is used (`clusters_effective`; `clusters` is $`G`$).
- *Small-sample term*: $`2/n^2`$ stands for two more disagreements among the $`n`$ judged papers, each a paper of its own. In clusters, what the judged papers have not shown may come a journal at a time: 240 judged papers without the item from 12 journals say much less than from 240 journals. The term is therefore multiplied by the judged papers per judged cluster, $`n / G_L`$, which gives $`2 / (n G_L)`$; it is $`2/n^2`$ when every judged paper has a cluster of its own. Two whole clusters, $`2/G_L^2`$, would be the extreme in which all papers of a journal are alike; it was tried and made the interval 1.5 to 2 times as wide as the term above does, with 10 to 50 clusters.
- *The same idea in surveys*: intervals for one proportion, that of Agresti and Coull among them, are used for clustered samples with the number of papers replaced by the effective number, which is the number divided by the design effect (compared by Franco et al., 2019). Made-up observations then weigh more too. They estimate the design effect from the sample, and find that this estimate is the main reason for intervals that are too narrow. The term here does not estimate it.
- *No exact interval without an assumption*: one that is right however alike the papers of a journal are must be right when they are all alike, and then $`G_L`$ journals are worth $`G_L`$ papers, however many were judged in each. It would be as wide as that. The interval here does not cover this extreme: with 15 to 40 journals, item and tool errors both the same in all papers of a journal, rates of 0.05 to 0.95 and many unjudged journals, going through all samples gave a lowest coverage of 0.87, 0.76 and 0.63 with 2, 5 and 10 judged papers in each (tools usable in the sense given under Stratified PPI++).
- *What this term assumes*: $`n / G_L`$ is Kish's design effect $`1 + (\bar{m} - 1)\rho`$ at its largest, $`\rho = 1`$, with $`\bar{m} = \sum_g m_g^2 / \sum_g m_g`$, the mean cluster size as a paper sees it. With strata, $`n_w / G_L`$ is the same for a weighted mean. So the term counts two more disagreements in papers that come a whole journal at a time: $`2/\bar{m}`$ journals, each moving the estimate by $`\bar{m}/n`$. Two disagreeing journals would be $`2/G_L^2`$, and $`2/(n G_L)`$ is the geometric mean of that and $`2/n^2`$.
- *Where it is too small* (the term is no cure for everything, and is meant to be used with the warning `MIN_RARE` below): where the rare thing is a journal and not a paper. The lowest coverage in the simulations below came with a tool that makes no errors, 15 to 20 journals, 10 or more judged papers in each, few papers not judged, and an item that a few journals have in most papers and most journals in almost none (or the reverse). The journals' rates are then very skewed, and a sample without one of the few looks sure of a low rate. With journals' rates of the same spread but not skewed the coverage was as intended. More judged papers from the same journals do not help: the term gets smaller, the journals stay as few. This is not special to the tool's errors, and a larger variance is only a rough remedy.
- *Clusters of different size*: a sum of squares over clusters is too small on average, since the mean is estimated from the same papers. Bell & McCaffrey (2002) show that $`G/(G - 1)`$ makes up for it only when all clusters have the same size. For the mean of independent papers in clusters the share that is left is $`1 - 1/G_{\text{eff}}`$, so $`G/(G - 1)`$ is too little for unequal clusters. Their degrees of freedom for this case are close to the $`G_{\text{eff}} - 1`$ used here (21.2 against 21.2 in one example, 4.7 against 4.1 with one journal of 100 papers and 14 of 10).
- *Few clusters*: with $`G_{\text{eff}} < 10`$ (`MIN_CLUSTERS`) no interval is given. The note warns that the interval may be too narrow when $`G_{\text{eff}} \cdot \min(\hat{\theta},\, 1 - \hat{\theta}) < 5`$ (`MIN_RARE`): when fewer than about 5 effective clusters' worth of papers has the rarer value (the item, or its absence). For a difference it is enough that one of the groups does. The number of clusters alone says less: half of the papers in 20 journals can have an item with an interval close to right, and 5% of the papers in 60 journals with one that is too narrow. Clusters of equal and of different size are concerned alike.
- *Weight*: $`\hat{\lambda}`$ is kept within 0 and 1 (for scores, their limit).
- *Strata* (`--strata`): in $`\varepsilon_g`$ and $`Z_g`$ each paper is compared with its stratum's rate and mean and has the weight $`W_h/n_h`$ or $`W_h/N_h`$; every paper also adds $`(\hat{\theta}_h - \hat{\theta}) / \sum_h (n_h + N_h)`$ to $`\varepsilon_g`$, since other journals would fill the strata in other shares. This is the Taylor linearization of $`\sum_h \widehat{W}_h \theta_h`$ with $`\widehat{W}_h = M_h / M`$, a ratio of two counts (Binder, 1981, derives such terms from the equation that defines the estimate): one more paper of stratum $`h`$ moves it by $`(\theta_h - \theta)/M`$ to first order. In a simulation with 150 journals, each with papers in one stratum, and rates of 0.1, 0.5 and 0.9 in three strata, the variance without it was 0.12 times the true one, and with it 1.01 times. The small-sample term is that of `ppi_stratified` times $`n_w / G_L`$, with $`n_w = 1 / \sum_h W_h^2 / n_h`$, the effective number of judged papers. A judged paper counts in $`G_L`$ with its weight.
- *Differences*: a journal can have papers in both groups (two years). Its error in the difference is its sum in the one group minus that in the other, so what the journal does the same way in both cancels; the squares of these differences are added up. Before that, each group's sums are multiplied by the root of its own $`G / (G - 1)`$, so that for groups without a common journal the variance is the sum of the two groups' variances. The smaller $`G_{\text{eff}}`$ of the two groups is used (`ppi_cluster_difference`).
- *Papers without a value* in the column are each a cluster of their own.

**Eligible papers and numbers** (`ppi_cluster_among` with `--eligible`, `ppi_cluster_number` with `--numbers`; ours, not in the paper). Both are a ratio of two means over all papers, as in [`ppi_among`](#rates-among-the-eligible-papers-ppi_among---eligible) and [`ppi_number`](#means-of-numbers-ppi_number---numbers). Each of the two means, with $`k = E`$ for the bottom and $`k = EY`$ for the top, has sums $`\varepsilon_{g,k}`$ and $`Z_{g,k}`$ over the clusters as above. What is different:

```math
\hat{\lambda} = \mathrm{clip}\!\left(\frac{\sum_g (\varepsilon_{g,EY} - \hat{R}_0\,\varepsilon_{g,E})(Z_{g,EY} - \hat{R}_0\,Z_{g,E})}{\sum_g (Z_{g,EY} - \hat{R}_0\,Z_{g,E})^2}\right), \qquad
\widehat{\mathrm{Cov}}_{kl} = \frac{G}{G-1}\sum_g (\varepsilon_{g,k} - \hat{\lambda} Z_{g,k})(\varepsilon_{g,l} - \hat{\lambda} Z_{g,l}) + \text{small-sample term}.
```

- *One weight* for both means, the best one for the ratio, with the limits of `ppi_among`. $`\hat{R}_0`$ is the ratio of the judged papers alone.
- *Interval*: Fieller's, from this covariance matrix, with the $`t`$ quantile for $`G_{\text{eff}} - 1`$ degrees of freedom. The effective number of clusters is the smallest of three: of all papers, of the judged ones, and of the judged papers that are eligible and have a value, or give a number.
- *Small-sample term*: that of `ppi_among` or `ppi_number`, multiplied by the judged papers per judged cluster as above.
- *An eligible paper without a value* is represented by the others of its stratum. Its part of the error is theirs; each paper with a value has a larger part for it.
- *Checks*: when every paper is eligible, the estimate, $`\hat{\lambda}`$ and the clusters' parts are those of `ppi_cluster`. When every paper is a cluster of its own, the results are close to those of `ppi_among` and `ppi_number`.

In a simulation with made-up journals of very unequal size (60 or 150 journals of about 16 or 10 papers, on average 15 to 58 effective ones; about 1% of the samples had fewer than 10 and so no interval), each with its own share of eligible papers, of the item and of the tool's errors (intraclass correlation 0.06 or 0.25) and its own mean of the numbers (0.13 or 0.43), with 150 or 400 judged papers, 30% or 70% of the papers eligible, rates of 0.1, 0.5 and 0.8, and a good and a poor tool (96 settings, 1,000 samples each), coverage of the 95% interval:

| | Plain, lowest (median) | Cluster-robust, lowest (median) | Mean width, cluster-robust / plain (median) |
|---|---|---|---|
| Rate among the eligible papers | 0.62 (0.91) | 0.94 (0.98) | 1.5 |
| Mean of a number | 0.53 (0.86) | 0.92 (0.96) | 1.5 |

The plain interval is not wrong here: it is for the papers in the table and not for all journals. The warning for rare values and the limits below are those of `ppi_cluster`. There is no such warning for means.

**How well it works.** Simulations with made-up journals: each has its own reporting rate (intraclass correlation 0.05 to 0.4) and its own tool error; the target is the rate over all possible journals. In 960 settings (20 to 1,000 journals of 3 or 10 papers on average, equal or very unequal; rates 0.05 to 0.9; a good and a poor tool; 100 or 200 judged papers drawn at random; 1,000 samples each), coverage of the 95% interval:

| Effective clusters | Settings | Plain PPI++, lowest (median) | Cluster-robust, lowest (median) | Mean width, cluster-robust / plain (median; highest) |
|---|---|---|---|---|
| under 10 | 96 | 0.52 (0.89) | 0.94 (1.00) | 2.00; 3.20 |
| 10 to 20 | 122 | 0.60 (0.91) | 0.94 (0.99) | 1.55; 2.64 |
| 20 to 30 | 70 | 0.50 (0.87) | 0.92 (0.98) | 1.66; 2.91 |
| 30 to 50 | 192 | 0.54 (0.91) | 0.93 (0.97) | 1.43; 2.62 |
| 50 to 80 | 199 | 0.68 (0.94) | 0.94 (0.97) | 1.21; 2.05 |
| 80 to 120 | 137 | 0.79 (0.96) | 0.94 (0.97) | 1.06; 1.65 |
| 120 or more | 144 | 0.82 (0.95) | 0.94 (0.96) | 1.08; 1.48 |

With the term $`2/n^2`$, used up to 0.4.0, the lowest coverage was 0.80 at 10 to 20 effective clusters, 0.82 at 20 to 30 and 0.86 at 30 to 50. The difference is larger for rare and nearly universal items: in 2,160 other settings (rates 0.02 to 0.97; intraclass correlation 0 to 0.3; 10 or 50 papers per journal; a tool that makes no errors, scattered ones, or errors in whole journals; 1,000 samples each) coverage was as low as 0.45 with 10 to 20 effective clusters and is now 0.89 or more; with 20 to 30 it was 0.69 and is 0.91, with 30 to 50 0.84 and 0.94. With more judged papers from as few journals it is lower: in 256 more settings (a tool that makes no errors; 15 to 100 journals; 100 or 400 judged papers; rates 0.05 to 0.5; 3,000 samples each) the lowest coverage was, by effective clusters:

| Rate, intraclass correlation | 10 to 20 | 20 to 50 | 50 or more |
|---|---|---|---|
| 0.05, 0.1 | 0.89 | 0.91 | 0.97 |
| 0.05, 0.3 | 0.80 | 0.84 | 0.92 |
| 0.1, 0.3 | 0.85 | 0.90 | 0.93 |
| 0.2, 0.3 | 0.89 | 0.92 | 0.94 |
| 0.5, 0.3 | 0.92 | 0.93 | 0.95 |

The low values are for 400 judged papers with few others (450 papers in all with 15 to 30 journals). With 400 judged of 3,000 papers the lowest coverage was 0.91, 0.91 and 0.93 in the three columns, and with 100 judged papers 0.94 or more.

The term alone does not repair these cases; the warning (`MIN_RARE`, above and below) marks them. In a new run of the same 256 settings (1,500 samples each) at least 98% of the samples had the warning in every setting with a coverage under 0.90, and all of them in the lowest ones (0.79 to 0.88). Among the samples without a warning the lowest coverage was 0.92 (119 settings with 200 such samples or more). So an interval with this warning should not be reported without it.

The limit 10 was chosen from simulations of the first kind with the old term, and the new term from the second kind, so neither is an independent check.

*The warning.* Up to 0.5.0 it was given below 50 effective clusters. Rules were compared in 661 settings drawn at random (12 to 400 journals; 50 to 400 judged papers and 50 to 3,000 others; rates 0.02 to 0.98; intraclass correlation 0.02 to 0.4; tools without errors, with scattered ones and with errors in whole journals; 1,000 samples each), and the chosen one was checked in 1,032 new ones:

| Warning, new settings | Samples with a warning | Lowest coverage in a setting, samples without a warning |
|---|---|---|
| fewer than 50 effective clusters | 70% | 0.80 |
| fewer than 5 for the rarer value | 54% | 0.93 |

For differences of two groups with the same journals (629 settings, 500 samples each) the coverage was 0.92 or more in every setting, with a warning or without. Most intervals with a warning are not too narrow either (97.7% held the rate in the new settings).

In 15 more settings (intraclass correlation 0.3; 200 to 500 samples each), with four years as strata the coverage was 0.95 to 0.97 (plain 0.74 to 0.93), for the difference of two periods 0.97 to 0.99 (plain 0.95 to 0.98: the journals are in both), and with the journals themselves as strata 0.93 to 0.95 (plain 0.44 to 0.48).

**Limits.**
- One level of clusters: publishers above journals are not allowed for. A publisher column can be given instead, but has fewer effective clusters.
- When whole journals were judged, not papers at random, only the `cluster_` columns are meant for it; the number of judged journals then counts. With 12 to 30 effective judged journals (nine settings, 1,500 samples each) the interval held the rate in 97% of the samples or more, and is wide.
- The same journal must be written in the same way in every row (an ISSN is safer than a name).
- The co-occurrence files do not use the clusters.

### Co-occurrence with PPI++ (`ppi_pair`, `cooccurrence_ppi.csv`)
**Principle.** The method rests on three steps.

1. *Co-occurrence is made of three rates.* The true $`2 \times 2`$ table of two items has four shares that sum to $`1`$, so three numbers fix it: the rate of $`A`$, the rate of $`B`$ and the share with both, $`\theta_{AB}`$. The conditional shares and $`\phi`$ are functions of these three. "Both reported" is itself a $`0/1`$ value of a paper, the product $`y^A y^B`$, so $`\theta_{AB}`$ is a rate like any other: the mean of a product.
2. *Each rate is corrected by an identity, not by a model of the errors.* For any $`\lambda`$ and any tool,

```math
\mathbb{E}[y] = \lambda\,\mathbb{E}[f] + \mathbb{E}[y - \lambda f].
```

   The first mean is estimated on the many papers with only the tool's value, the second (the tool's net error) on the judged papers. If the judged papers are a random sample, both estimate means of the same population and the tool's error cancels, whatever it is. With $`y = y^A y^B`$ and $`f = f^A f^B`$, the second mean is the net error on "both" as it occurs, errors that come together on the two items included. The Rogan-Gladen pair correction (Section 5) never sees that error: it builds it from the $`Se`$ and $`Sp`$ of the single items, which is right only if the errors are independent given the true values.
3. *The three estimates are correlated, and the intervals use that.* They come from the same papers: a paper with both items counts in all three. Their covariance matrix carries this over to a ratio or to $`\phi`$; treating them as independent would give wrong widths, because errors of numerator and denominator partly cancel.

**Estimator.**
For two items $`A`$ and $`B`$ let $`y^{AB} = y^A y^B`$ and $`f^{AB} = f^A f^B`$ (both items reported, both found). A paper counts as judged when both items have a yes / no reference value; at least `MIN_LABELLED` such papers are needed. The three means $`(\theta_A, \theta_B, \theta_{AB})`$ are PPI++ means as above, each with its own $`\hat{\lambda}_j`$, so $`\hat{\theta}_{AB}`$ is `ppi_mean` of the products. Their covariance matrix is

```math
\widehat{\Sigma}_{jk} = \hat{\lambda}_j\hat{\lambda}_k\frac{\widehat{\mathrm{Cov}}_U(f^j, f^k)}{N} + \frac{\widehat{\mathrm{Cov}}_L(y^j - \hat{\lambda}_j f^j,\; y^k - \hat{\lambda}_k f^k)}{n} + \frac{K_{jk}}{n^2}, \qquad K = \begin{pmatrix} 2 & 0 & 1 \\ 0 & 2 & 1 \\ 1 & 1 & 2 \end{pmatrix}.
```

With `--strata`, means and covariances are combined with the weights $`W_h`$ and $`W_h^2`$ as in `ppi_stratified`: one $`\hat{\lambda}_j`$ per mean for all strata, the last term becomes $`K_{jk}\sum_h W_h^3/n_h^2`$, and the strata's shares add $`\sum_h W_h (\hat{\theta}_{h,j} - \hat{\theta}_j)(\hat{\theta}_{h,k} - \hat{\theta}_k) / M`$.

**The term $`K / n^2`$ is ours.** Its diagonal is the $`2/n^2`$ of the single rates. The covariance of 1 between "both" and each item says that half of the added disagreements on "both" are disagreements on that item too. It was chosen with an earlier interval of $`\phi`$ (below): with 0 there the intervals of $`\phi`$ were wider than needed, and without the term they held the true value in as few as 25% of the samples.

- *What it stands for*: $`K = \sum_k d_k d_k^\top`$ for four disagreements $`d = (d_A, d_B, d_{AB})`$ between reference and tool: $`(1, 0, 1)`$ and $`(1, 0, 0)`$ on $`A`$, one in a paper that has $`B`$, so that "both" is wrong too, and one in a paper that has not; and $`(0, 1, 1)`$ and $`(0, 1, 0)`$ on $`B`$. So it treats the other item as present in half of these papers. It is not the covariance matrix of two independent items with rates of $`1/2`$: that is proportional to $`K`$ except for the last entry, which would be 1.5 and not 2, and no pair of $`0/1`$ items has exactly $`K`$.
- *What it ensures*: the eigenvalues of $`K`$ are $`2 - \sqrt{2} \approx 0.59`$, $`2`$ and $`2 + \sqrt{2}`$. The rest of $`\widehat{\Sigma}`$ is a sum of covariance matrices, with no negative eigenvalue, so $`\widehat{\Sigma}`$ is positive definite, with no eigenvalue below $`0.59/n^2`$ (with strata $`0.59 \sum_h W_h^3/n_h^2`$), also when the judged papers show no variation at all. The variance on the right of Fieller's inequality below is then above 0 for every $`r`$, and no interval has width 0 before it is cut to its range. It does not make a rate of 0 or 1 usable as a divisor: such measures stay undefined (below). Nor does it prove the coverage.
- *Why it does not follow the estimated rates*: when both items are rare, a disagreement on one of them is seldom in a paper that has the other, so the covariance of 1 is larger than it would be. One could put the estimated rates in place of the half: with $`a`$ and $`b`$ for the rates of $`A`$ and $`B`$, the covariances of "both" with $`A`$ and $`B`$ become $`2b`$ and $`2a`$, and its variance $`2a + 2b`$. Two things speak against it.
  - Near 0 the term then vanishes where it is needed: with no judged paper that has either item, nothing would be added to the variance of "both".
  - With the variance kept at 2 and only the covariances following the rates, the matrix has the determinant $`8(1 - a^2 - b^2)`$. It is no covariance matrix when $`a^2 + b^2 > 1`$, so for two common items.

  A fixed $`K`$ has neither problem. It was compared in 198 settings with the same data ($`n`$ 50 to 200; 2,000 unjudged papers; rates 0.02 to 0.3, and 0.6 and 0.9; $`\phi`$ 0, 0.3 and 0.7; three tools; 1,000 samples each). "Rare" are the settings with both rates 0.1 or less, "common" those with both 0.6 or more:

  | Lowest coverage | Rare: share of both | Rare: $`P(B \mid A)`$ | Rare: $`\phi`$ | Common: share of both | Common: $`P(B \mid A)`$ | Common: $`\phi`$ |
  |---|---|---|---|---|---|---|
  | fixed $`K`$ (used) | 0.94 | 0.95 | 0.97 | 0.95 | 0.94 | 0.96 |
  | only the covariances follow the rates | 0.94 | 0.97 | 0.98 | 0.95 | 0.92 | 0.00 |
  | the variance of "both" too | 0.44 | 0.77 | 0.86 | 0.95 | 0.95 | 0.95 |

  For rare items the covariance of 1 makes the intervals narrower, not wider (those of $`P(B \mid A)`$ by 7% on average), and they still hold the true value often enough.

- *Share of both*: $`\hat{\theta}_{AB} \pm z\sqrt{\widehat{\Sigma}_{AB,AB}}`$, within $`[0, 1]`$.
- *Conditional shares*: $`P(B \mid A) = \theta_{AB} / \theta_A`$ with **Fieller's interval** (1954), all $`r`$ in $`[0, 1]`$ with

```math
(\hat{\theta}_{AB} - r\hat{\theta}_A)^2 \le z^2\,(\widehat{\Sigma}_{AB,AB} - 2r\,\widehat{\Sigma}_{A,AB} + r^2\,\widehat{\Sigma}_{A,A}).
```

  When $`\hat{\theta}_A`$ is not clearly above $`0`$ this set can be all of $`[0, 1]`$ or two pieces; the interval given spans them. If the whole set lies outside $`[0, 1]`$, the interval is the nearer end, with width $`0`$ (as when any interval here is cut to $`[0, 1]`$).
- *Phi*: $`\hat{\phi} = (\hat{\theta}_{AB} - \hat{\theta}_A\hat{\theta}_B) / \sqrt{\hat{\theta}_A(1-\hat{\theta}_A)\hat{\theta}_B(1-\hat{\theta}_B)}`$, also a ratio, $`\phi = T / D`$ with $`T = \theta_{AB} - \theta_A\theta_B`$ and $`D = \sqrt{\theta_A(1-\theta_A)\theta_B(1-\theta_B)}`$. Its interval is again **Fieller's**, all $`r`$ in $`[-1, 1]`$ with

```math
(\hat{T} - r\hat{D})^2 \le z^2\,(g_T - r\,g_D)^\top \widehat{\Sigma}\,(g_T - r\,g_D),
```

  where $`g_T`$ and $`g_D`$ are the gradients of $`T`$ and $`D`$ (delta method). Up to 0.4.0 the interval was the normal one on Fisher's scale, $`\tanh(\mathrm{artanh}\,\hat{\phi} \pm z\,\mathrm{se}(\hat{\phi}) / (1 - \hat{\phi}^2))`$. Its division by $`1 - \hat{\phi}^2`$ makes it useless near $`\pm 1`$: the small-sample term keeps the standard error above $`0`$, so for two items that always come together the interval was $`-1`$ to $`1`$. It could also miss the true value there, since it never reaches $`\pm 1`$. Fieller's set needs no such division, so $`\pm 1`$ is an ordinary point for it. Fieller derived it for a ratio of two normally distributed estimates; $`\hat{T}`$ and $`\hat{D}`$ are functions of three means, normal only approximately, so it is an approximation here. It is weakest where a rate is close to 0 or 1: there $`D`$ is near 0 and its gradient large.
- *Bounds*: for the values shown, $`\hat{\theta}_A`$ and $`\hat{\theta}_B`$ are kept within $`[0, 1]`$ and $`\hat{\theta}_{AB}`$ within the Fréchet bounds they allow (noted when that moved it); an interval is widened to hold its value when needed. A conditional share given an item with rate $`0`$, and $`\phi`$ of an item with rate $`0`$ or $`1`$, are not defined and left empty.
- *Earlier work*: the two items together put each paper in one of four classes. Double sampling with a fallible classification into any number of classes is due to Tenenbein (1972). Tang et al. (2013) use such judged papers for the odds ratio of two items that are both misclassified, with errors that may depend on each other and on the other item. They fit a model by maximum likelihood; here three means are corrected, each with its own $`\hat{\lambda}_j`$.
- *No assumption about the errors*: the judged papers show how the tool errs on the two items together, so the errors need not be independent given the true values, unlike `corrected_pair` (Section 5).
- *How well it works*: in a simulation over 768 settings ($`n`$ 30 to 200; $`N`$ 500 and 5,000; rates 0.05 to 0.95; $`\phi`$ -0.1 to 0.5 where the rates allow it; $`Se`$ / $`Sp`$ 0.95 / 0.98 and 0.75 / 0.90; errors on the two items independent or shared; 4,000 samples each) the lowest coverage of the 95% interval was 0.94 for the share of both and 0.95 for the conditional shares (samples in which the share is defined). For $`\phi`$ a simulation over 3,900 settings ($`n`$ 30 to 500; $`\phi`$ from -1 to 1 where the rates allow it; also a tool without errors; 4,000 samples each) gave a lowest coverage of 0.92, and 0.945 or more in all but six settings. With 100 judged papers, against the interval on Fisher's scale:

  | True $`\lvert\phi\rvert`$ | Lowest coverage, Fisher | Lowest coverage, Fieller | Mean width, Fisher | Mean width, Fieller |
  |---|---|---|---|---|
  | 0 to 0.5 | 0.96 | 0.95 | 0.51 | 0.58 |
  | 0.7 | 0.96 | 0.97 | 0.57 | 0.55 |
  | 0.9 | 0.93 | 0.98 | 0.86 | 0.46 |
  | 0.95 | 0.89 | 0.98 | 1.00 | 0.33 |
  | 0.98 | 0.73 | 0.98 | 1.32 | 0.36 |
  | 1 | 0.05 | 0.97 | 1.49 | 0.28 |

  For $`\lvert\phi\rvert`$ up to 0.5 the interval is a little wider than the one on Fisher's scale (with 30 papers 1.27 instead of 1.15, with 500 the same). With strata (40 settings, $`\phi`$ 0 to 1) the lowest coverage was 0.95. Intervals are wider than needed with few judged papers. $`\hat{\phi}`$ is biased towards $`0`$ or below with few judged papers and rare items (on average $`-0.035`$ at $`n = 30`$ and $`-0.007`$ at $`n = 200`$, at most $`0.10`$ and $`0.04`$ in one setting). The form of the term was chosen with these simulations, so they are not an independent check of it.
- *Search for bad cases*: a later search did not use fixed settings. It drew 4,080 tables and tools at random ($`n`$ 20 to 200, many unjudged papers; usual tools, poor ones, and any joint distribution of reference and tool). A second one ($`n`$ 30 to 200) moved from the worst of its own random cases towards lower coverage and checked the lowest with 100,000 new samples. The lowest coverage was 0.918 for the share of both, 0.925 for a conditional share and 0.952 for $`\phi`$ (samples in which the measure is defined). The share of both is a rate, and is as weak as single rates are.
- *Against an exact interval*: exact intervals exist for any continuous function of the shares of several classes (Sachs et al., 2025). With a tool there are 16 combinations of reference and tool, too many samples to go through. With a tool that says nothing only the judged papers count, and it can be done. For $`P(B \mid A)`$ ($`n`$ 20, 40 and 100) the interval here had a lowest coverage of 0.94 to 0.95 and an exact one made from it 0.95, mostly 0.87 to 1.06 times as wide. For $`\phi`$ ($`n = 20`$) it had 0.99 and the exact one 0.96, mostly 0.69 to 0.88 times as wide: with few judged papers the interval of $`\phi`$ is wider than it has to be.

### Design-based supervised learning input (`dsl_rows`, `--dsl`)
For regressions on predicted outcomes (such as reporting trends by year or journal) using the `dsl` R package (Egami et al., 2023), `dsl_input.csv` outputs one row per readable paper with:
- `labelled` ($`1`$ if the paper is in `--reference`, else $`0`$) and paper-level selection probability `sample_prob` ($`\pi_i > 0`$), taken from `--sample-prob-column`, `--sample-prob`, the within-stratum judged fraction $`n_{\text{judged}, h} / (n_h + N_h)`$ under `--strata`, or the overall judged fraction among readable papers. Any stratum (or full sample) with zero judged papers is refused because design-based inverse-probability weights divide by $`\pi_i`$.
- For each item column `COL`: reference value `COL` (`1`, `0`, or empty), indicator `COL_labelled` ($`1`$ if `COL` has a `yes`/`no` reference value), tool prediction `COL_pred` ($`0/1`$ or a score), and item-specific probability:

```math
\text{COL\_sample\_prob}_i = \pi_i \times \frac{\text{judged papers (in paper } i\text{'s stratum) with a yes/no for COL}}{\text{judged papers (in paper } i\text{'s stratum)}}.
```

When every judged paper has a `yes`/`no` for `COL`, `COL_sample_prob` equals `sample_prob`. When some judged papers are `unclear` or `n/a`, `COL_labelled` is $`0`$ for them and `COL_sample_prob` adjusts the inverse-probability weight under the assumption that `unclear`/`n/a` judgements are missing at random within each stratum. If no judged paper in a stratum has a `yes`/`no` for `COL`, `COL_sample_prob` is left empty and noted.

### Assumptions and failure modes of PPI++ and DSL
- **Random sampling from the mapped papers**: $`L`$ must be a random sample (or stratified random sample with `--strata`) of the same population as $`U`$. Never pass tuning papers or hand-picked papers as `--reference`: tuning papers agree artificially well with the tool, biasing the rectifier toward zero and hiding real tool error.
- **No transportability needed**: unlike Rogan-Gladen, PPI++ and DSL remain asymptotically valid even if the tool's $`Se`$ and $`Sp`$ are poor or vary with covariates, as long as the sampling probabilities are known and strictly positive.
- **MAR for `unclear`/`n/a`**: if papers judged `unclear` have systematically different true rates or tool error than papers judged `yes`/`no`, treating them as unjudged introduces bias.

---

## 4. Rogan-Gladen error correction, combined rates and group differences

This correction is optional (`--accuracy`): it is for a map of papers of which no random sample was judged. With such a sample use PPI++ (Section 3), which needs neither assumption below.

Code: `src/accuracy.py` (`measures`, `item_accuracy`, `not_corrected`, `corrected`, `combined`, `combined_interval`), `src/make_map.py` (`rates`, `differences`).

### Item accuracy (`item_accuracy.csv`)
From an evaluation sample (`compare.py --results`), let $`\mathrm{TP}, \mathrm{FP}, \mathrm{FN}, \mathrm{TN}`$ be the confusion-matrix counts, with $`P = \mathrm{TP} + \mathrm{FN}`$ positives, $`N_{\text{neg}} = \mathrm{TN} + \mathrm{FP}`$ negatives, sensitivity $`\widehat{Se} = \mathrm{TP} / P`$, specificity $`\widehat{Sp} = \mathrm{TN} / N_{\text{neg}}`$, and positive predictive value $`\widehat{\mathrm{PPV}} = \mathrm{TP} / (\mathrm{TP} + \mathrm{FP})`$.

All three are given with Wilson 95% intervals (Section 2) and the counts $`P`$ and $`N_{\text{neg}}`$. No item is passed or failed by a cut-off. A selection on the same sample that gives $`\widehat{Se}`$ and $`\widehat{Sp}`$ would bias the corrected rates of the items that pass, and the interval of a corrected rate already grows when $`Se`$ or $`Sp`$ rest on few papers.

An item is corrected (rates, group differences and co-occurrence) when both $`\widehat{Se}`$ and $`\widehat{Sp}`$ could be computed ($`P > 0`$, $`N_{\text{neg}} > 0`$) and $`\widehat{Se} + \widehat{Sp} > 1`$, i.e. the tool does better than chance; otherwise only the raw rate is given and the `note` says why. When $`\widehat{Se} + \widehat{Sp}`$ is not far above 1 the correction divides by a small number: the corrected rate is unstable, and many draws may be dropped (below). Judge a random sample and use PPI++ for such an item.

### Standard Rogan-Gladen estimator
If the tool has true sensitivity $`Se`$ and specificity $`Sp`$, the expected raw rate is $`p = Se\,\pi + (1 - Sp)(1 - \pi)`$. Inverting gives the Rogan-Gladen estimator (Rogan & Gladen, 1978):

```math
\hat{\pi}_{\mathrm{RG}}(\hat{p}, \widehat{Se}, \widehat{Sp}) = \mathrm{clip}_{[0, 1]}\!\left(\frac{\hat{p} + \widehat{Sp} - 1}{\widehat{Se} + \widehat{Sp} - 1}\right), \qquad \text{defined when } \widehat{Se} + \widehat{Sp} > 1.
```

### Combined estimator with `--known`
When `--known` provides known binary values for $`n_{\text{known}}`$ readable papers in a group ($`k_{\text{known}}`$ positive) and $`n`$ remaining readable papers have only tool values ($`f`$ positive, $`\hat{p} = f / n`$), these papers are kept as observed and only the remaining papers are corrected (`combined`):

```math
\hat{\pi}_{\mathrm{comb}} = \frac{k_{\text{known}} + n\,\hat{\pi}_{\mathrm{RG}}(\hat{p}, \widehat{Se}, \widehat{Sp})}{n_{\text{known}} + n}.
```

When $`n_{\text{known}} = 0`$ this reduces to $`\hat{\pi}_{\mathrm{RG}}`$; when $`n = 0`$ it reduces to $`k_{\text{known}} / n_{\text{known}}`$. This prevents double-correcting annotated (and especially tuning) papers with an out-of-sample $`Se`$ that does not apply to them.

### Monte Carlo 95% intervals (`combined_interval`)
Point uncertainty in $`\hat{p}`$, $`\widehat{Se}`$, $`\widehat{Sp}`$ and (when `--known` is used) $`k_{\text{known}} / n_{\text{known}}`$ is propagated by $`D = 4000`$ deterministic Monte Carlo draws (`--draws`, `--seed`). In draw $`d = 1, \dots, D`$, independent **Jeffreys Beta** draws are taken:

```math
p^{(d)} \sim \mathrm{Beta}(f + 0.5,\; n - f + 0.5) \quad (\text{if } n > 0)
```

```math
Se^{(d)} \sim \mathrm{Beta}(\mathrm{TP} + 0.5,\; \mathrm{FN} + 0.5), \qquad Sp^{(d)} \sim \mathrm{Beta}(\mathrm{TN} + 0.5,\; \mathrm{FP} + 0.5)
```

```math
\pi_{\text{known}}^{(d)} \sim \mathrm{Beta}(k_{\text{known}} + 0.5,\; n_{\text{known}} - k_{\text{known}} + 0.5) \quad (\text{if } n_{\text{known}} > 0)
```

and combined as $`c^{(d)} = \bigl(n_{\text{known}}\pi_{\text{known}}^{(d)} + n\,\hat{\pi}_{\mathrm{RG}}(p^{(d)}, Se^{(d)}, Sp^{(d)})\bigr) / (n_{\text{known}} + n)`$.

**MethodTrace adjustments and details:**
- *Superpopulation draw on known papers*: $`k_{\text{known}}`$ is replaced by $`n_{\text{known}}\pi_{\text{known}}^{(d)}`$ in every draw so that the known subset also carries sampling uncertainty, matching the superpopulation estimand of the Wilson interval and PPI++.
- *Per-draw clipping and dropped draws*: $`\hat{\pi}_{\mathrm{RG}}`$ is clipped to $`[0, 1]`$ inside each draw. When there are papers to correct ($`n > 0`$), any draw with $`Se^{(d)} + Sp^{(d)} \le 1`$ is dropped and the count of dropped draws is reported in the `note` column.
- *Quantiles*: the 2.5% and 97.5% bounds are taken from the sorted valid draws at indices `int(0.025 * m)` and `int(0.975 * m)` (clamped to `m - 1`).

### Group differences with shared error (`differences.csv`)
With `--accuracy` and `--by`, for each group $`g \ge 1`$ compared against the first group $`g = 0`$, the point difference is $`\hat{\pi}_{\mathrm{comb}, g} - \hat{\pi}_{\mathrm{comb}, 0}`$. In each Monte Carlo draw $`d`$, a **single** pair $`(Se^{(d)}, Sp^{(d)})`$ is shared across all groups while each group draws its own $`p_g^{(d)}`$ and $`\pi_{\text{known}, g}^{(d)}`$ independently, yielding $`\Delta_g^{(d)} = c_g^{(d)} - c_0^{(d)}`$. Sharing $`(Se^{(d)}, Sp^{(d)})`$ removes part of the common error: without clipping or known papers the difference is $`(p_g - p_0) / (Se + Sp - 1)`$, so the shift by $`1 - Sp`$ cancels and the scale $`Se + Sp - 1`$ does not. The interval is usually narrower than the two marginal intervals suggest.

### Assumptions and failure modes
- **Transportability**: $`Se`$ and $`Sp`$ measured on the evaluation sample must hold on the target corpus. If the target corpus differs in publisher layout, period, discipline or wording, $`\hat{\pi}_{\mathrm{RG}}`$ is biased. (Use PPI++ when a random sample of the target corpus itself can be judged.)
- **Non-differential error**: `differences.csv` assumes $`(Se, Sp)`$ is identical in every group. Check this on the reference standard with `compare.py --by` (Section 6).
- **Boundary behaviour**: clipping to $`[0, 1]`$ and the Jeffreys $`+0.5`$ pseudo-counts pull intervals slightly inward when true rates are near $`0`$ or $`1`$ and $`n`$ is small.

---

## 5. Error-corrected co-occurrence and $`\phi`$

Code: `src/accuracy.py` (`pair_measures`, `corrected_pair`, `corrected_pair_interval`), `src/make_map.py` (`cooccurrence`).

### Observed pair measures
For two items $`A`$ and $`B`$ over $`n`$ readable papers with observed cell counts $`(n_{11}, n_{10}, n_{01}, n_{00})`$ (both, $`A`$ only, $`B`$ only, neither):

- $`\text{share\_both} = n_{11} / n`$
- $`\text{b\_given\_a} = n_{11} / (n_{11} + n_{10})`$, $`\quad \text{a\_given\_b} = n_{11} / (n_{11} + n_{01})`$
- $`\text{jaccard} = n_{11} / (n_{11} + n_{10} + n_{01})`$
- $`\phi = \dfrac{n_{11} n_{00} - n_{10} n_{01}}{\sqrt{(n_{11}+n_{10})(n_{01}+n_{00})(n_{11}+n_{01})(n_{10}+n_{00})}}`$ (undefined if any marginal is $`0`$).

### Matrix inversion under conditional independence (`corrected_pair`)
Let the true $`2 \times 2`$ probability table $`P`$ and the observed table $`Q`$ be

```math
P = \begin{pmatrix} p_{11} & p_{10} \\ p_{01} & p_{00} \end{pmatrix}, \qquad Q = \begin{pmatrix} q_{11} & q_{10} \\ q_{01} & q_{00} \end{pmatrix},
```

and define each item's misclassification matrix:

```math
M_A = \begin{pmatrix} Se_A & 1 - Sp_A \\ 1 - Se_A & Sp_A \end{pmatrix}, \qquad M_B = \begin{pmatrix} Se_B & 1 - Sp_B \\ 1 - Se_B & Sp_B \end{pmatrix}.
```

If the tool's errors on $`A`$ and $`B`$ are **conditionally independent** given the true values $`(Y_A, Y_B)`$, then $`Q = M_A P M_B^\top`$. When $`Se_A + Sp_A > 1`$ and $`Se_B + Sp_B > 1`$, both matrices are invertible with

```math
M^{-1} = \frac{1}{Se + Sp - 1}\begin{pmatrix} Sp & -(1 - Sp) \\ -(1 - Se) & Se \end{pmatrix},
```

and the unconstrained estimate of the joint cell is:

```math
\tilde{p}_{11} = \bigl(M_A^{-1} Q (M_B^{-1})^\top\bigr)_{11} = \sum_{k=0}^{1}\sum_{m=0}^{1} (M_A^{-1})_{0k}\, Q_{km}\, (M_B^{-1})_{0m}.
```

**MethodTrace finite-sample adjustment (Fréchet-bound projection):**
Direct inversion $`M_A^{-1} Q (M_B^{-1})^\top`$ can produce negative cells or cells inconsistent with clipped marginal rates. MethodTrace instead takes the clipped single-item Rogan-Gladen marginals $`a = \hat{\pi}_{\mathrm{RG}}(q_{11}+q_{10}, Se_A, Sp_A)`$ and $`b = \hat{\pi}_{\mathrm{RG}}(q_{11}+q_{01}, Se_B, Sp_B)`$, and projects $`\tilde{p}_{11}`$ onto the **Fréchet bounds** implied by those marginals:

```math
\hat{p}_{11} = \min\!\bigl(\min(a, b),\; \max(\max(0, a + b - 1),\, \tilde{p}_{11})\bigr)
```

and reconstructs the full table as $`(\hat{p}_{11},\; a - \hat{p}_{11},\; b - \hat{p}_{11},\; 1 - a - b + \hat{p}_{11})`$ (clamped at $`0`$ against floating-point underflow). This guarantees:
1. Every corrected cell is in $`[0, 1]`$ and the four cells sum to $`1`$.
2. The row and column margins equal the single-item Rogan-Gladen rates: the `corrected_rate` values in `rates.csv` when `--known` is not used. With `--known`, `rates.csv` has the combined rates of Section 4, which the co-occurrence does not use, so the margins differ.

Corrected `share_both`, `b_given_a`, `a_given_b` and `phi` are then evaluated on this projected table (the Jaccard index is given for the observed table only).

### Monte Carlo 95% intervals (`corrected_pair_interval`)
In each draw $`d = 1, \dots, D`$:
- Observed shares are drawn from a **Jeffreys Dirichlet** distribution: $`Q^{(d)} \sim \mathrm{Dirichlet}(n_{11}+0.5,\; n_{10}+0.5,\; n_{01}+0.5,\; n_{00}+0.5)`$ (via independent $`\mathrm{Gamma}(c + 0.5, 1)`$ draws normalized by their sum).
- $`(Se_A^{(d)}, Sp_A^{(d)}, Se_B^{(d)}, Sp_B^{(d)})`$ are drawn independently from their Jeffreys Beta distributions.
- `corrected_pair` is evaluated on $`(Q^{(d)}, Se_A^{(d)}, Sp_A^{(d)}, Se_B^{(d)}, Sp_B^{(d)})`$.

**MethodTrace details:**
- Draws where $`Se_A^{(d)} + Sp_A^{(d)} \le 1`$ or $`Se_B^{(d)} + Sp_B^{(d)} \le 1`$ are dropped (counted in `note`).
- If a draw hits a boundary where $`a^{(d)} \in \{0, 1\}`$ or $`b^{(d)} \in \{0, 1\}`$, $`\phi^{(d)}`$ is undefined. Such draws are counted (`no_phi`) and omitted from the $`\phi`$ interval; if the point estimate $`\hat{\phi}`$ itself is undefined, no $`\phi`$ interval is output.
- `--known` values are **not** substituted into co-occurrence: all readable papers are corrected uniformly, and the `note` column states this. With `--reference`, `cooccurrence_ppi.csv` has the PPI++ estimates (Section 3), which do not use $`Se`$ and $`Sp`$.

### Assumptions and failure modes
- **Conditional independence of errors**: if the tool tends to fail on $`A`$ and $`B`$ in the same papers (for example, a missed Methods heading causes false negatives on both), errors in the $`(1, 1)`$ or $`(0, 0)`$ reference strata are positively correlated and $`\hat{p}_{11}`$ and $`\hat{\phi}`$ are biased upward. Shared errors in the discordant strata $`(1, 0)`$ or $`(0, 1)`$ bias them downward. Check this assumption on a reference standard with `compare.py --pair-errors` (Section 6).

---

## 6. Assumption checks on a reference standard (`annotation/compare.py`)

### Group-level $`Se`$ and $`Sp`$ check (`--by`, `--groups`, `--group-results`)
Code: `annotation/compare.py` (`newcombe`, `group_results`).

To check the non-differential error assumption behind `differences.csv` (and subgroup `rates.csv`), `compare.py --by` computes $`\widehat{Se}`$ and $`\widehat{Sp}`$ with 95% Wilson intervals in each group, and compares each group $`g \ge 1`$ against the first group $`g = 0`$ using **Newcombe's hybrid score interval** (Newcombe, 1998, Method 10). Let $`[l_1, u_1]`$ and $`[l_2, u_2]`$ be the 95% Wilson intervals for $`p_1 = k_1 / n_1`$ and $`p_2 = k_2 / n_2`$, and $`d = p_2 - p_1`$:

```math
\text{CI}_{95\%}(p_2 - p_1) = \Bigl[\, d - \sqrt{(p_2 - l_2)^2 + (u_1 - p_1)^2},\;\; d + \sqrt{(u_2 - p_2)^2 + (p_1 - l_1)^2} \,\Bigr].
```

A group is flagged in the `flag` column when $`|d| \ge 0.10`$ (`DIFF_FLAG`) **and** the interval excludes $`0`$. A lack of flags in a small validation sample does not prove equal $`Se / Sp`$; read the interval widths directly.

### Pairwise conditional error independence check (`--pair-errors`)
Code: `annotation/compare.py` (`_hypergeom`, `_convolve`, `_two_sided`, `pair_errors`).

To check the conditional independence assumption behind `corrected_pair` (Section 5), for each pair of items $`(A, B)`$ with at least one error on each item, the papers with binary reference values for both are partitioned into the four true-value strata $`g \in \{(1,1), (1,0), (0,1), (0,0)\}`$ of size $`m_g`$. Testing pooled over all papers would be invalid whenever $`Se \ne Sp`$, because error rates depend on the true values.

Two exact stratified permutation checks are computed by **convolving four independent hypergeometric distributions** (one per stratum $`g`$, conditioning on the stratum marginals):

1. **Shared errors (`errors_both`, `expected_both`, `p_at_least`)**:
   In stratum $`g`$, let $`e_{A,g}`$ and $`e_{B,g}`$ be the numbers of tool errors on $`A`$ and $`B`$. Under conditional independence, the number of papers with errors on both items in stratum $`g`$ follows $`\mathrm{Hypergeometric}(m_g, e_{A,g}, e_{B,g})`$ with mean $`e_{A,g} e_{B,g} / m_g`$. Summing across the four independent strata gives:
   - Expected shared errors: $`E_{\text{exp}} = \sum_g e_{A,g} e_{B,g} / m_g`$.
   - Exact null distribution: $`D = H_{(1,1)} * H_{(1,0)} * H_{(0,1)} * H_{(0,0)}`$ (`_convolve`).
   - One-sided upper-tail probability: $`p_{\ge} = P_D(X \ge E_{\text{obs}})`$.

2. **Joint tool detections (`tool_both`, `tool_both_expected`, `p_two_sided`)**:
   Shared errors in concordant strata $`(1,1)`$ and $`(0,0)`$ increase `tool_both` (biasing corrected co-occurrence upward), while shared errors in discordant strata $`(1,0)`$ and $`(0,1)`$ decrease `tool_both` (biasing it downward) and can cancel when errors are pooled. To detect bias in either direction directly on the cell `corrected_pair` starts from, let $`f_{A,g}`$ and $`f_{B,g}`$ be the numbers of papers where the tool outputs `1` on $`A`$ and $`B`$ in stratum $`g`$. Under conditional independence, the count of papers where the tool finds both items in stratum $`g`$ follows $`\mathrm{Hypergeometric}(m_g, f_{A,g}, f_{B,g})`$:
   - Expected joint detections: $`T_{\text{exp}} = \sum_g f_{A,g} f_{B,g} / m_g`$.
   - Exact null distribution: $`D_T = H^T_{(1,1)} * H^T_{(1,0)} * H^T_{(0,1)} * H^T_{(0,0)}`$.
   - Two-sided Fisher-style $`p`$-value: $`p_{\text{two}} = \sum_{k:\, D_T(k) \le D_T(T_{\text{obs}})(1 + 10^{-7})} D_T(k)`$ (the $`1 + 10^{-7}`$ tolerance avoids missing tied probabilities due to floating-point rounding).

**Important caveat**: $`p`$-values are not adjusted for the number of item pairs tested. Treat `pair_errors` as a diagnostic screen to identify pairs whose errors share a structural cause, not as a formal multiple-testing procedure.

---

## 7. Agreement between annotators (`annotation/agree.py`)

Code: `annotation/agree.py` (`pair_row`, `all_row`, `kappa`, `alpha`, `specific`). For each item, over the papers for which at least two people said yes or no. The people are taken as given and the papers as a random sample, so an interval says how the numbers would vary with other papers, not with other people. For two people, a paper with `unclear` or `n/a` of either is left out and counted (`unclear_or_na`). In the row `all`, of three or more people, only these answers are left out: the paper still counts in `papers` when two others said yes or no, and in `unclear_or_na` too, so `papers` and `unclear_or_na` can add up to more than `judged`.

### Two people
With $`a`$ papers called yes by both, $`b`$ and $`c`$ by one only, $`d`$ no by both and $`n = a + b + c + d`$:

- *Agreement*: $`(a + d)/n`$ with its Clopper-Pearson interval.
- *Agreement on yes and on no* (Cicchetti and Feinstein, 1990): $`2a/(2a + b + c)`$ and $`2d/(2d + b + c)`$. With $`g = a/(a + b + c)`$ the first is $`2g/(1 + g)`$, which rises with $`g`$; its interval is the Clopper-Pearson interval of $`g`$ put into it.
- *Cohen's kappa* (1960): $`\hat{\kappa} = 1 - (b + c)/(n\,\hat{q})`$ with $`\hat{q} = \hat{p}_1(1 - \hat{p}_2) + \hat{p}_2(1 - \hat{p}_1)`$, the share of papers on which they would differ by chance ($`\hat{p}_1 = (a+b)/n`$, $`\hat{p}_2 = (a+c)/n`$). There is none when both gave the same one answer to every paper ($`\hat{q} = 0`$).
- *Its interval* is the large-sample one of Fleiss, Cohen and Everitt (1969), computed after $`1/2`$ is added to each of the four counts, and widened to $`\hat{\kappa}`$ if that lies outside. It is centred on the value with these counts, as the Agresti-Coull interval is, so with few papers it is not symmetric around $`\hat{\kappa}`$. Without the $`1/2`$ it fails for rare items and near-perfect agreement: with $`b + c = 0`$ its width is 0. In a simulation over 3,100 settings (20 to 300 papers; 3% to 97% yes; two people with errors of 0.2% to 25% each) it held the true value in 95% of the samples in the median setting and in 90% in the lowest; the usual interval in 91% and 9%.

### Any number of people
*Krippendorff's alpha* (2004) for two categories. Let $`m_u \ge 2`$ be the number of yes / no answers to paper $`u`$ and $`y_u`$ the yes among them. With the sums over the papers $`M = \sum m_u`$, $`Y = \sum y_u`$, $`N = M - Y`$ and $`D = \sum 2y_u(m_u - y_u)/(m_u - 1)`$:

```math
\hat{\alpha} = 1 - \frac{(M - 1)\,D}{2\,Y N}.
```

- Papers may have different numbers of answers, and those of different people. For two people $`\hat{\alpha}`$ is close to $`\hat{\kappa}`$; it differs when one says yes more often than the other, which kappa takes as part of chance and alpha as disagreement.
- *Its interval* comes from the delta method for $`DM/(2YN)`$ with the papers as independent units, after two papers with as many answers as the paper with most are added: $`1/2`$ with yes only, $`1/2`$ with no only, $`1`$ with half of each. For two people these are the counts added for kappa, and here too the interval is not symmetric around the estimate. When a few papers have many more answers than the others (a pilot by the whole team), the added papers weigh more and the lower end moves down: 40 papers judged by two people, 20 yes, 16 no and 4 on which they differ, give $`0.80`$ ($`0.56`$ to $`0.96`$); one more paper that ten people call yes gives $`0.82`$ ($`0.53`$ to $`0.97`$). In a simulation over 3,300 settings (2, 3, 4 or 6 people; 20 to 300 papers; everybody judges all papers, each paper has two of the people, or answers are missing at random; some papers hard for all) it held the true value in 95% of the samples in the median setting and in 89.5% in the lowest; such a pilot was not among them.
- *Agreement* in the row `all` is that of all pairs of answers to the same paper, in all, on yes and on no. It has no interval: pairs of the same paper are not independent.

### Numbers
An item that asks for a number (`number_row`, `number_alpha`) is first an item as above: does the paper give one? Then, over the papers in which two or more people gave one:

- *Agreement*: the share of papers in which two people gave the same number, with its Clopper-Pearson interval. In the row `all` it is that of all pairs of numbers of the same paper, without an interval.
- *Krippendorff's alpha* for interval data. With $`m_u \ge 2`$ numbers $`x_{ui}`$ of paper $`u`$, their mean $`\bar{x}_u`$, and the mean $`\bar{x}`$ of all $`M = \sum m_u`$ numbers:

```math
\hat{\alpha} = 1 - \frac{M - 1}{M} \cdot \frac{\sum_u \frac{m_u}{m_u - 1} \sum_i (x_{ui} - \bar{x}_u)^2}{\sum_u \sum_i (x_{ui} - \bar{x})^2}.
```

- The two answer different questions. People who read the same number from a paper should agree exactly, so the share of the same numbers is the one to report first. Alpha says how much the differences matter beside those between papers: 60 against 60.5 hardly lowers it, 6 against 60 does.
- *No interval for alpha*: one or two large differences decide it. An interval from the usual large-sample variance would be too narrow when none of them is among the papers judged.

### Assumptions and failure modes
- **Agreement is not correctness**: people who share a misreading agree. The estimates of Sections 3 to 5 take the final answers as true.
- **The papers judged by several people are a random part** of those judged. With strata of different sampling rates the numbers are those of the papers judged, not weighted to all papers.
- **Judged alone**: the numbers mean little when the people saw each other's answers. `agree` therefore refuses the file of the final answers.

---

## 8. References

- Agresti, A., & Coull, B. A. (1998). Approximate is better than "exact" for interval estimation of binomial proportions. *The American Statistician*, 52(2), 119–126. https://doi.org/10.1080/00031305.1998.10480550
- Agresti, A., & Min, Y. (2005). Simple improved confidence intervals for comparing matched proportions. *Statistics in Medicine*, 24(5), 729–740.
- Angelopoulos, A. N., Bates, S., Fannjiang, C., Jordan, M. I., & Zrnic, T. (2023). Prediction-powered inference. *Science*, 382(6671), 669–674.
- Angelopoulos, A. N., Duchi, J. C., & Zrnic, T. (2026). PPI++: Efficient prediction-powered inference. *The Annals of Applied Statistics*, 20(3), 2235–2252. https://doi.org/10.1214/26-aoas2215
- Bell, R. M., & McCaffrey, D. F. (2002). Bias reduction in standard errors for linear regression with multi-stage samples. *Survey Methodology*, 28(2), 169–181.
- Binder, D. A. (1981). On the variances of asymptotically normal estimators from complex surveys. *Survey Methodology*, 7(2), 157–170.
- Bonett, D. G., & Price, R. M. (2012). Adjusted Wald confidence interval for a difference of binomial proportions based on paired data. *Journal of Educational and Behavioral Statistics*, 37(4), 479–488.
- Broska, D., & Howes, M. (2026). Cluster-robust prediction-powered inference. *arXiv:2610.09601*.
- Cicchetti, D. V., & Feinstein, A. R. (1990). High agreement but low kappa: II. Resolving the paradoxes. *Journal of Clinical Epidemiology*, 43(6), 551–558.
- Clopper, C. J., & Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika*, 26(4), 404–413.
- Cochran, W. G. (1977). *Sampling techniques* (3rd ed.). Wiley.
- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37–46.
- Egami, N., Hinck, M., Stewart, B. M., & Wei, H. (2023). Using imperfect surrogates for downstream inference: Design-based supervised learning for social science applications of large language models. *Advances in Neural Information Processing Systems (NeurIPS)*, 36.
- Fieller, E. C. (1954). Some problems in interval estimation. *Journal of the Royal Statistical Society: Series B (Methodological)*, 16(2), 175–185.
- Fisch, A., Maynez, J., Hofer, R. A., Dhingra, B., Globerson, A., & Cohen, W. W. (2024). Stratified prediction-powered inference for hybrid language model evaluation. *arXiv:2406.04291*.
- Fleiss, J. L., Cohen, J., & Everitt, B. S. (1969). Large sample standard errors of kappa and weighted kappa. *Psychological Bulletin*, 72(5), 323–327.
- Franco, C., Little, R. J. A., Louis, T. A., & Slud, E. V. (2019). Comparative study of confidence intervals for proportions in complex sample surveys. *Journal of Survey Statistics and Methodology*, 7(3), 334–364. https://doi.org/10.1093/jssam/smy019
- Kim, D., & Steele, R. J. (2026). Conjugate Bayesian chain-rule prediction-powered inference for binary prevalence estimation. *Transactions on Machine Learning Research*. https://openreview.net/forum?id=75xIeUlse6
- Kish, L. (1965). *Survey sampling*. Wiley.
- Krippendorff, K. (2004). *Content analysis: An introduction to its methodology* (2nd ed.). Sage.
- Lee, S.-C. (2010). Likelihood based confidence intervals for the difference of proportions in two doubly sampled data with a common false-positive error rate. *Communications of the Korean Statistical Society*, 17(5), 679–688. https://doi.org/10.5351/CKSS.2010.17.5.679
- Lee, S.-C., & Choi, B.-S. (2009). Interval estimation of population proportion in a double sampling scheme (in Korean). *Korean Journal of Applied Statistics*, 22(6), 1289–1300. https://doi.org/10.5351/KJAS.2009.22.6.1289
- Lu, S., Wang, W., & Xie, T. (2024). Exact interval estimation for the linear combination of binomial proportions. *Statistical Methods in Medical Research*, 33(3), 465–479. https://doi.org/10.1177/09622802241229200
- Mani, P., Xu, P., Lipton, Z., & Oberst, M. (2026). No free lunch: Non-asymptotic analysis of prediction-powered inference. *Proceedings of the 43rd International Conference on Machine Learning*, PMLR 306. *arXiv:2505.20178*.
- Mozer, R. (2026). *PPI is the difference estimator: Recognizing the survey sampling roots of prediction-powered inference*. arXiv:2603.19160. https://arxiv.org/abs/2603.19160
- Newcombe, R. G. (1998). Interval estimation for the difference between independent proportions: comparison of eleven methods. *Statistics in Medicine*, 17(8), 873–890.
- Neyman, J. (1938). Contribution to the theory of sampling human populations. *Journal of the American Statistical Association*, 33(201), 101–116. https://doi.org/10.1080/01621459.1938.10503378
- Owen, A. B. (2013). Variance reduction. In *Monte Carlo theory, methods and examples* (chapter 8). https://artowen.su.domains/mc/
- Price, R. M., & Bonett, D. G. (2004). An improved confidence interval for a linear function of binomial proportions. *Computational Statistics & Data Analysis*, 45(3), 449–456.
- Qiu, S.-F., Poon, W.-Y., & Tang, M.-L. (2016). Confidence intervals for proportion difference from two independent partially validated series. *Statistical Methods in Medical Research*, 25(5), 2250–2273. https://doi.org/10.1177/0962280213519718
- Raats, V. M., & Moors, J. J. A. (2000). *Double checking for two error types* (CentER Discussion Paper 2000-120). Tilburg University.
- Rogan, W. J., & Gladen, B. (1978). Estimating prevalence from the results of a screening test. *American Journal of Epidemiology*, 107(1), 71–76.
- Rubin, D. B. (1981). The Bayesian bootstrap. *The Annals of Statistics*, 9(1), 130–134. https://doi.org/10.1214/aos/1176345338
- Sachs, M. C., Gabriel, E. E., & Fay, M. P. (2025). Improved small-sample inference for functions of parameters in the k-sample multinomial problem. *Scandinavian Journal of Statistics*, 52(4), 1881–1898. https://doi.org/10.1111/sjos.70013
- Tang, L., Lyles, R. H., Ye, Y., Lo, Y., & King, C. C. (2013). Extended matrix and inverse matrix methods utilizing internal validation data when both disease and exposure status are misclassified. *Epidemiologic Methods*, 2(1), 49–66. https://doi.org/10.1515/em-2013-0008
- Tenenbein, A. (1970). A double sampling scheme for estimating from binomial data with misclassifications. *Journal of the American Statistical Association*, 65(331), 1350–1361.
- Tenenbein, A. (1972). A double sampling scheme for estimating from misclassified multinomial data with applications to sampling inspection. *Technometrics*, 14(1), 187–202.
- Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209–212.
- Wilson, E. B., & Hilferty, M. M. (1931). The distribution of chi-square. *Proceedings of the National Academy of Sciences*, 17(12), 684–688.
- Zou, G. Y., & Donner, A. (2008). Construction of confidence limits about effect measures: A general approach. *Statistics in Medicine*, 27(10), 1693–1702.
- Zrnic, T. (2024). A note on the prediction-powered bootstrap. *arXiv:2405.18379*.
