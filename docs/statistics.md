# Statistical methods

This document sets out the estimators, intervals and assumption checks implemented in `src/accuracy.py`, `src/ppi.py`, `src/make_map.py` and `annotation/compare.py`. For each method it separates the standard formula from the finite-sample adjustments made in MethodTrace, and states the assumptions under which the numbers hold.

For a simulation check of the PPI++ intervals on a development sample, see [ppi_coverage.md](ppi_coverage.md). For file formats and command-line options, see [architecture/outputs.md](architecture/outputs.md).

---

## 1. Common estimand and missing values

### Superpopulation estimand
Every rate and interval in MethodTrace targets the **superpopulation** behind the set of papers — the reporting probability $`\pi`$ in the broader literature from which the papers were drawn — rather than the finite-sample proportion of the exact files on disk. No finite-population correction is applied. When the judged sample is a large fraction of the mapped papers, empirical coverage against the mapped set's own proportion runs above 95% (see [ppi_coverage.md](ppi_coverage.md)).

### Unread papers
Papers that the batch could not read (damaged PDF, scanned PDF without a text layer, unreadable XML) have empty cells in `paper_item_table.csv`. Every estimator — raw rates, Rogan-Gladen and combined rates, co-occurrence, PPI++ and DSL input — excludes unread papers, so all outputs share the same target population: **papers the tool can read**. If unreadable papers differ systematically in their reporting (for example, older scanned PDFs), estimates apply only to readable papers and that limitation should be stated alongside the results.

### Missing reference judgements (`unclear`, `n/a`, empty)
In a filled reference-standard workbook, a row marked `unclear`, `n/a` or left blank has no binary (`0`/`1`) reference value for that item:
- `annotation/compare.py` drops the row from that item's $`2 \times 2`$ table (and from pairwise/group checks involving it).
- `make_map --reference` treats the paper as unjudged for that item in `rates.csv` and `differences.csv`.
- `make_map --ppi` counts the paper among the unjudged papers for that item (recording the count in `judged_no_value`) and assumes missingness is at random (MAR) conditional on the stratum.
- `make_map --dsl` sets `COL_labelled = 0` for that item and adjusts the item-specific selection probability `COL_sample_prob` accordingly (Section 5).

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

## 3. Rogan-Gladen error correction, combined rates and group differences

Code: `src/accuracy.py` (`tier`, `corrected`, `combined`, `combined_interval`), `src/make_map.py` (`rates`, `differences`).

### Accuracy tiers
From an evaluation sample (`compare.py --results`), let $`\mathrm{TP}, \mathrm{FP}, \mathrm{FN}, \mathrm{TN}`$ be the confusion-matrix counts, with $`P = \mathrm{TP} + \mathrm{FN}`$ positives, $`N_{\text{neg}} = \mathrm{TN} + \mathrm{FP}`$ negatives, sensitivity $`\widehat{Se} = \mathrm{TP} / P`$, specificity $`\widehat{Sp} = \mathrm{TN} / N_{\text{neg}}`$, and positive predictive value $`\widehat{\mathrm{PPV}} = \mathrm{TP} / (\mathrm{TP} + \mathrm{FP})`$.

| Tier | Criterion | Treated as |
|---|---|---|
| `not_measured` | No evaluation results given (`--accuracy` not used) | Raw rate only |
| `person` | `person_decides: true` in the items file, or fails `map` cut-offs | Evidence shown; raw rate only |
| `not_estimable` | $`P < 20`$ or $`N_{\text{neg}} < 20`$ | Too few cases to estimate $`Se / Sp`$; raw rate only |
| `auto` | $`\widehat{Se} \ge 0.90`$, $`\widehat{Sp} \ge 0.95`$, $`P \ge 30`$, $`N_{\text{neg}} \ge 20`$ | Corrected rate and individual-paper judgement |
| `map` | $`\widehat{Se} \ge 0.65`$, $`\widehat{Sp} \ge 0.95`$, $`P \ge 20`$, $`N_{\text{neg}} \ge 20`$ | Corrected rate only (aggregate map) |

These count floors assume an evaluation sample of at least `MIN_SAMPLE = 80` papers (smaller samples emit a warning on stderr). Only items in tiers `auto` and `map` receive corrected rates, group differences and corrected co-occurrence.

### Standard Rogan-Gladen estimator
If the tool has true sensitivity $`Se`$ and specificity $`Sp`$, the expected raw rate is $`p = Se\,\pi + (1 - Sp)(1 - \pi)`$. Inverting gives the Rogan-Gladen estimator (Rogan & Gladen, 1978):

```math
\hat{\pi}_{\mathrm{RG}}(\hat{p}, \widehat{Se}, \widehat{Sp}) = \mathrm{clip}_{[0, 1]}\!\left(\frac{\hat{p} + \widehat{Sp} - 1}{\widehat{Se} + \widehat{Sp} - 1}\right), \qquad \text{defined when } \widehat{Se} + \widehat{Sp} > 1.
```

### Combined estimator with `--reference`
When `--reference` provides hand-judged binary values for $`n_{\text{known}}`$ readable papers in a group ($`k_{\text{known}}`$ positive) and $`n`$ remaining readable papers have only tool values ($`f`$ positive, $`\hat{p} = f / n`$), the reference papers are kept as observed and only the remaining papers are corrected (`combined`):

```math
\hat{\pi}_{\mathrm{comb}} = \frac{k_{\text{known}} + n\,\hat{\pi}_{\mathrm{RG}}(\hat{p}, \widehat{Se}, \widehat{Sp})}{n_{\text{known}} + n}.
```

When $`n_{\text{known}} = 0`$ this reduces to $`\hat{\pi}_{\mathrm{RG}}`$; when $`n = 0`$ it reduces to $`k_{\text{known}} / n_{\text{known}}`$. This prevents double-correcting annotated (and especially tuning) papers with an out-of-sample $`Se`$ that does not apply to them.

### Monte Carlo 95% intervals (`combined_interval`)
Point uncertainty in $`\hat{p}`$, $`\widehat{Se}`$, $`\widehat{Sp}`$ and (when `--reference` is used) $`k_{\text{known}} / n_{\text{known}}`$ is propagated by $`D = 4000`$ deterministic Monte Carlo draws (`--draws`, `--seed`). In draw $`d = 1, \dots, D`$, independent **Jeffreys Beta** draws are taken:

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
- *Superpopulation draw on reference papers*: $`k_{\text{known}}`$ is replaced by $`n_{\text{known}}\pi_{\text{known}}^{(d)}`$ in every draw so that the known-reference subset also carries sampling uncertainty, matching the superpopulation estimand of the Wilson interval and PPI++.
- *Per-draw clipping and dropped draws*: $`\hat{\pi}_{\mathrm{RG}}`$ is clipped to $`[0, 1]`$ inside each draw. When there are papers to correct ($`n > 0`$), any draw with $`Se^{(d)} + Sp^{(d)} \le 1`$ is dropped and the count of dropped draws is reported in the `note` column.
- *Quantiles*: the 2.5% and 97.5% bounds are taken from the sorted valid draws at indices `int(0.025 * m)` and `int(0.975 * m)` (clamped to `m - 1`).

### Group differences (`differences.csv`)
With `--accuracy` and `--by`, for each group $`g \ge 1`$ compared against the first group $`g = 0`$, the point difference is $`\hat{\pi}_{\mathrm{comb}, g} - \hat{\pi}_{\mathrm{comb}, 0}`$. In each Monte Carlo draw $`d`$, a **single** pair $`(Se^{(d)}, Sp^{(d)})`$ is shared across all groups while each group draws its own $`p_g^{(d)}`$ and $`\pi_{\text{known}, g}^{(d)}`$ independently, yielding $`\Delta_g^{(d)} = c_g^{(d)} - c_0^{(d)}`$. Sharing $`(Se^{(d)}, Sp^{(d)})`$ cancels common misclassification error in the difference, producing narrower intervals than comparing two marginal intervals.

### Assumptions and failure modes
- **Transportability**: $`Se`$ and $`Sp`$ measured on the evaluation sample must hold on the target corpus. If the target corpus differs in publisher layout, period, discipline or wording, $`\hat{\pi}_{\mathrm{RG}}`$ is biased. (Use PPI++ when a random sample of the target corpus itself can be judged.)
- **Non-differential error**: `differences.csv` assumes $`(Se, Sp)`$ is identical in every group. Check this on the reference standard with `compare.py --by` (Section 6).
- **Boundary behaviour**: clipping to $`[0, 1]`$ and the Jeffreys $`+0.5`$ pseudo-counts pull intervals slightly inward when true rates are near $`0`$ or $`1`$ and $`n`$ is small.

---

## 4. Error-corrected co-occurrence and $`\phi`$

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
2. The row and column margins equal the single-item `corrected_rate` values in `rates.csv`.

Corrected `b_given_a`, `a_given_b`, `jaccard` and `phi` are then evaluated on this projected table.

### Monte Carlo 95% intervals (`corrected_pair_interval`)
In each draw $`d = 1, \dots, D`$:
- Observed shares are drawn from a **Jeffreys Dirichlet** distribution: $`Q^{(d)} \sim \mathrm{Dirichlet}(n_{11}+0.5,\; n_{10}+0.5,\; n_{01}+0.5,\; n_{00}+0.5)`$ (via independent $`\mathrm{Gamma}(c + 0.5, 1)`$ draws normalized by their sum).
- $`(Se_A^{(d)}, Sp_A^{(d)}, Se_B^{(d)}, Sp_B^{(d)})`$ are drawn independently from their Jeffreys Beta distributions.
- `corrected_pair` is evaluated on $`(Q^{(d)}, Se_A^{(d)}, Sp_A^{(d)}, Se_B^{(d)}, Sp_B^{(d)})`$.

**MethodTrace details:**
- Draws where $`Se_A^{(d)} + Sp_A^{(d)} \le 1`$ or $`Se_B^{(d)} + Sp_B^{(d)} \le 1`$ are dropped (counted in `note`).
- If a draw hits a boundary where $`a^{(d)} \in \{0, 1\}`$ or $`b^{(d)} \in \{0, 1\}`$, $`\phi^{(d)}`$ is undefined. Such draws are counted (`no_phi`) and omitted from the $`\phi`$ interval; if the point estimate $`\hat{\phi}`$ itself is undefined, no $`\phi`$ interval is output.
- `--reference` values are **not** substituted into co-occurrence: all readable papers are corrected uniformly, and the `note` column states this.

### Assumptions and failure modes
- **Conditional independence of errors**: if the tool tends to fail on $`A`$ and $`B`$ in the same papers (for example, a missed Methods heading causes false negatives on both), errors in the $`(1, 1)`$ or $`(0, 0)`$ reference strata are positively correlated and $`\hat{p}_{11}`$ and $`\hat{\phi}`$ are biased upward. Shared errors in the discordant strata $`(1, 0)`$ or $`(0, 1)`$ bias them downward. Check this assumption on a reference standard with `compare.py --pair-errors` (Section 6).

---

## 5. Prediction-powered inference (PPI++), stratified PPI and DSL input

Code: `src/ppi.py` (`ppi_mean`, `ppi_stratified`, `dsl_rows`), `src/make_map.py` (`ppi_rates`, `strata_of`).

### Standard PPI++ estimator (`ppi_mean`)
Given a random sample of $`n`$ hand-judged readable papers $`L = \{(y_i, f_i)\}_{i=1}^n`$ (reference $`y_i \in \{0,1\}`$, tool $`f_i \in \{0,1\}`$) and $`N`$ unjudged readable papers $`U = \{f_j\}_{j=1}^N`$ from the same corpus, the PPI++ estimator (Angelopoulos, Duchi & Zrnic, 2023/2024) is:

```math
\hat{\theta} = \hat{\lambda}\,\bar{f}_U + \frac{1}{n}\sum_{i \in L}(y_i - \hat{\lambda} f_i)
```

with power-tuning weight (clipped to $`[0, 1]`$ so the estimator is asymptotically no less efficient than the labelled sample alone):

```math
\hat{\lambda} = \mathrm{clip}_{[0, 1]}\!\left(\frac{\widehat{\mathrm{Cov}}_L(y, f_L)}{(1 + n / N)\,\widehat{\mathrm{Var}}_{L \cup U}(f)}\right)
```

where $`\widehat{\mathrm{Cov}}_L`$ and $`\widehat{\mathrm{Var}}`$ use the $`m - 1`$ sample denominator, and $`\hat{\lambda} = 0`$ if $`N = 0`$ or $`\widehat{\mathrm{Var}}_{L \cup U}(f) = 0`$. The asymptotic CLT variance and 95% normal interval are:

```math
\widehat{V} = \hat{\lambda}^2 \frac{\widehat{\mathrm{Var}}_U(f)}{N} + \frac{\widehat{\mathrm{Var}}_L(y - \hat{\lambda} f)}{n}, \qquad \hat{\theta} \pm z\sqrt{\widehat{V}}.
```

For comparison, the labelled sample alone has mean $`\bar{y}_L`$, variance $`\widehat{V}_{\text{sample}} = \widehat{\mathrm{Var}}_L(y)/n`$, and reported efficiency ratio $`\text{gain} = \widehat{V}_{\text{sample}} / \widehat{V}`$ (the approximate factor by which the judged sample would need to grow to match the PPI++ interval width).

### MethodTrace finite-sample adjustments to PPI++
The standard normal PPI++ interval can collapse to zero width or under-cover in small judged samples, especially for rare or near-universal items and highly accurate tools. MethodTrace adds six explicit adjustments; all but the third are flagged in the `note` column of `rates_ppi.csv`:

1. **Minimum labelled size**: groups with $`n < \text{MIN\_LABELLED} = 10`$ return no PPI estimate.
2. **Boundary clipping**: $`\hat{\theta}`$ and both CI bounds are clipped to $`[0, 1]`$. When the unclipped $`\hat{\theta}`$ falls outside $`[0, 1]`$, `clamped` is set and noted.
3. **Single unjudged paper ($`N = 1`$):** $`\widehat{\mathrm{Var}}_U(f)`$ is not defined for one observation; rather than setting it to $`0`$ (which would understate variance), $`\widehat{\mathrm{Var}}_{L \cup U}(f)`$ is used in its place.
4. **Zero-disagreement variance floor ($`1/n^2`$):** when $`N > 0`$, every judged paper agrees with the tool ($`y_i = f_i`$ for all $`i \in L`$), and $`\widehat{\mathrm{Var}}_L(y - \hat{\lambda} f) / n < 1/n^2`$, the rectifier variance term is raised to $`1/n^2`$.
   - *Rationale*: zero disagreements in $`n`$ papers does not prove zero error; it only bounds the error rate at order $`1/n`$. With $`\lambda = 1`$, a single disagreement among $`n`$ papers ($`n - 1`$ zeros and one $`\pm 1`$) has sample variance $`\frac{1}{n-1}\bigl[(n-1)\frac{1}{n^2} + (1 - \frac{1}{n})^2\bigr] = \frac{1}{n}`$, so dividing by $`n`$ gives variance $`1/n^2`$. Raising the zero-disagreement term to $`1/n^2`$ gives zero and one disagreements similar widths. Because the floor is $`O(1/n^2)`$ against a variance of order $`O(1/n)`$ and ceases to trigger as $`n`$ grows whenever the tool has any non-zero error rate, large-sample behaviour is unchanged.
5. **One-valued judged sample ($`\sum_{i \in L} y_i \in \{0, n\}`$):** here $`\widehat{\mathrm{Cov}}_L(y, f_L) = 0 \implies \hat{\lambda} = 0`$, $`\hat{\theta} = \bar{y}_L \in \{0, 1\}`$, and both normal intervals would have width $`0`$. Both the PPI++ interval and the sample-alone interval are replaced by the sample's Wilson 95% interval $`\text{wilson}(\sum y_i, n)`$, `gain` is left empty, and the $`1/n^2`$ floor is not applied.
6. **Small minority warning (`FEW_MINORITY = 5`)**: when $`0 < \min(\sum y_i, n - \sum y_i) < 5`$, the normal approximation can still be slightly too narrow (see [ppi_coverage.md](ppi_coverage.md)), and the `note` column flags the row.

### Finite-sample bias of PPI++
Although $`\hat{\theta}`$ is strictly unbiased for any *fixed* $`\lambda`$, estimating $`\hat{\lambda}`$ from the same labelled sample $`L`$ introduces an $`O(1/n)`$ finite-sample bias:
- When $`\sum y_i \in \{0, n\}`$, $`\hat{\lambda} = 0`$ and the estimate stays at $`0`$ or $`1`$ instead of pulling toward $`\bar{f}_U`$.
- Even when $`0 < \sum y_i < n`$, correlation between $`\hat{\lambda}`$ and $`(\bar{f}_U - \bar{f}_L)`$ produces a small negative bias for rare items ($`\pi < 0.5`$), a symmetric positive bias for near-universal items ($`\pi > 0.5`$), and near-zero bias around $`\pi \approx 0.5`$.

In the coverage simulation ([ppi_coverage.md](ppi_coverage.md)), this bias is roughly $`\pm 0.015`$ at $`n = 25`$, halves each time $`n`$ doubles, and is $`\le 0.005`$ from $`n = 100`$.

### Stratified PPI (`ppi_stratified`, `--strata`)
When judged papers were sampled independently within strata $`h = 1, \dots, H`$ (for example, equal numbers per publication year) with different sampling fractions, pooling them in `ppi_mean` would weight each stratum by its judged share rather than its corpus share. With `--strata COLUMN`:
- Empty strata (all papers unread, $`n_h + N_h = 0`$) have weight $`0`$ and are dropped. If only one stratum remains (for example, inside a `--by` subgroup that matches the stratification column), `ppi_mean` is called directly.
- Every remaining stratum must have $`n_h \ge \text{MIN\_LABELLED} = 10`$; otherwise no stratified PPI rate is returned.
- Each stratum gets its own `ppi_mean` estimate $`\hat{\theta}_h^{\text{raw}}`$ (unclipped) and variance $`\widehat{V}_h`$, combined with corpus-share weights $`W_h = (n_h + N_h) / \sum_{j=1}^H (n_j + N_j)`$:

```math
\hat{\theta}_{\text{strat}} = \mathrm{clip}_{[0, 1]}\!\left(\sum_{h=1}^H W_h\,\hat{\theta}_h^{\text{raw}}\right), \qquad \widehat{V}_{\text{strat}} = \sum_{h=1}^H W_h^2\,\widehat{V}_h, \qquad \text{CI}_{95\%} = \mathrm{clip}_{[0,1]}\!\bigl(\hat{\theta}_{\text{strat}} \pm z\sqrt{\widehat{V}_{\text{strat}}}\bigr).
```

**MethodTrace finite-sample adjustments for stratified PPI:**
- *Unclipped stratum averaging*: strata are averaged using their unclipped `raw_rate` and clipped only once at the total. Clipping each small stratum first would truncate negative errors at $`0`$ (or positive errors at $`1`$) without truncating errors of the opposite sign, creating cumulative boundary bias across many strata.
- *Effective variance for Wilson-fallback strata*: if stratum $`h`$ has $`\sum_{i \in L_h} y_i \in \{0, n_h\}`$, its normal variance is $`0`$ and its own interval is the Wilson interval $`[l_h, u_h]`$. To avoid letting that stratum contribute zero variance to $`\widehat{V}_{\text{strat}}`$, MethodTrace substitutes an effective variance derived from the Wilson half-width:

  $$\widehat{V}_h = \left(\frac{u_h - l_h}{2z}\right)^2.$$

  This is a pragmatic approximation rather than an exact stratified score interval: it ensures a one-valued stratum contributes non-zero uncertainty to the weighted sum, while keeping the symmetric normal combination $`\sum W_h^2 \widehat{V}_h`$. When a stratum uses this fallback, the `note` column states so. That stratum enters $`\hat{\theta}_{\text{strat}}`$ with its sample mean ($`0`$ or $`1`$), not the Wilson centre, so when such a stratum carries most of the weight the symmetric combined interval can differ a little from an exact stratified score interval.
- *Stratum-level minority warning*: `FEW_MINORITY` is checked against the smallest minority count across the non-Wilson strata, rather than the pooled minority count.

### Design-based supervised learning input (`dsl_rows`, `--dsl`)
For regressions on predicted outcomes (such as reporting trends by year or journal) using the `dsl` R package (Egami et al., 2023), `dsl_input.csv` outputs one row per readable paper with:
- `labelled` ($`1`$ if the paper is in `--reference`, else $`0`$) and paper-level selection probability `sample_prob` ($`\pi_i > 0`$), taken from `--sample-prob-column`, `--sample-prob`, the within-stratum judged fraction $`n_{\text{judged}, h} / (n_h + N_h)`$ under `--strata`, or the overall judged fraction among readable papers. Any stratum (or full sample) with zero judged papers is refused because design-based inverse-probability weights divide by $`\pi_i`$.
- For each item column `COL`: reference value `COL` (`1`, `0`, or empty), indicator `COL_labelled` ($`1`$ if `COL` has a `yes`/`no` reference value), tool prediction `COL_pred`, and item-specific probability:

```math
\text{COL\_sample\_prob}_i = \pi_i \times \frac{\text{judged papers (in paper } i\text{'s stratum) with a yes/no for COL}}{\text{judged papers (in paper } i\text{'s stratum)}}.
```

When every judged paper has a `yes`/`no` for `COL`, `COL_sample_prob` equals `sample_prob`. When some judged papers are `unclear` or `n/a`, `COL_labelled` is $`0`$ for them and `COL_sample_prob` adjusts the inverse-probability weight under the assumption that `unclear`/`n/a` judgements are missing at random within each stratum. If no judged paper in a stratum has a `yes`/`no` for `COL`, `COL_sample_prob` is left empty and noted.

### Assumptions and failure modes of PPI++ and DSL
- **Random sampling from the mapped papers**: $`L`$ must be a random sample (or stratified random sample with `--strata`) of the same population as $`U`$. Never pass tuning papers or hand-picked papers to `--ppi` or `--dsl`: tuning papers agree artificially well with the tool, biasing the rectifier toward zero and hiding real tool error.
- **No transportability needed**: unlike Rogan-Gladen, PPI++ and DSL remain asymptotically valid even if the tool's $`Se`$ and $`Sp`$ are poor or vary with covariates, as long as the sampling probabilities are known and strictly positive.
- **MAR for `unclear`/`n/a`**: if papers judged `unclear` have systematically different true rates or tool error than papers judged `yes`/`no`, treating them as unjudged introduces bias.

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

To check the conditional independence assumption behind `corrected_pair` (Section 4), for each pair of items $`(A, B)`$ with at least one error on each item, the papers with binary reference values for both are partitioned into the four true-value strata $`g \in \{(1,1), (1,0), (0,1), (0,0)\}`$ of size $`m_g`$. Testing pooled over all papers would be invalid whenever $`Se \ne Sp`$, because error rates depend on the true values.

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

## 7. References

- Angelopoulos, A. N., Bates, S., Fannjiang, C., Jordan, M. I., & Zrnic, T. (2023). Prediction-powered inference. *Science*, 382(6671), 669–674.
- Angelopoulos, A. N., Duchi, J. C., & Zrnic, T. (2023/2024). PPI++: Efficient prediction-powered inference. *arXiv:2311.01453*.
- Egami, N., Hinck, M., Stewart, B. M., & Wei, H. (2023). Using imperfect surrogates for downstream inference: Design-based supervised learning for social science applications of large language models. *Advances in Neural Information Processing Systems (NeurIPS)*, 36.
- Newcombe, R. G. (1998). Interval estimation for the difference between independent proportions: comparison of eleven methods. *Statistics in Medicine*, 17(8), 873–890.
- Rogan, W. J., & Gladen, B. (1978). Estimating prevalence from the results of a screening test. *American Journal of Epidemiology*, 107(1), 71–76.
- Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209–212.
