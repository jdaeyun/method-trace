# Rates over many papers: map, workbook and compare

How to judge a random sample, and how to get rates, differences and co-occurrence
with intervals from it. The formulas and their assumptions:
[statistics.md](statistics.md).

## The map: rates, corrections and co-occurrence

Make the map from a paper x item table: reporting rates (overall and by
group), rates corrected for the tool's error, and how often
items are reported together (the formulas and their assumptions:
[statistics.md](statistics.md)):

    methodtrace map results/paper_item_table.csv --out map/ \
        --reference judged_sample.csv --papers papers_info.csv --by year

The table does not have to come from `methodtrace batch`. Any CSV with a
column `paper_id` and one column of 1 / 0 per item will do, so the answers
of an LLM or another tool can go to `methodtrace map` as they are. For
example `llm.csv` has a row for every paper, and `judged.csv` has a
person's answers for a random sample of them:

    llm.csv                        judged.csv

    paper_id,two_coders            paper_id,two_coders
    smith2021,1                    smith2021,1
    lopez2022,0                    lopez2022,1
    chen2020,1
    ...                            ...

    methodtrace map llm.csv --reference judged.csv --out map/

An empty cell means no answer: the paper is left out for that item. In
place of 1 / 0 a column may hold scores from 0 to 1, such as an LLM's
probability of "yes" or the share of "yes" in five runs; with `--reference`
the intervals are then often a little narrower than with 1 / 0 (3 to 5% in
simulations). The person's values stay
1 / 0. More on this, and the conditions:
[parsed_papers.md](parsed_papers.md).

Five ways to get a rate, from the least to the most input:

| Estimate | Options | Needs | File |
|---|---|---|---|
| Raw rate (Wilson interval) | none | the paper x item table | `rates.csv` |
| Prediction-powered (PPI++) | `--reference REFERENCE.csv` | reference values for a random sample of the mapped papers | `rates_ppi.csv` |
| The same for the broader literature (Cluster-Robust PPI++) | `--reference REFERENCE.csv --cluster journal` | as for PPI++, and each paper's journal; many journals | `rates_ppi.csv` (`cluster_` columns) |
| Corrected for measured error (Rogan-Gladen, Monte Carlo interval) | `--accuracy RESULTS.csv` | Se and Sp from a separate evaluation sample | `rates.csv` |
| Input for design-based supervised learning (DSL, R package `dsl`) | `--reference REFERENCE.csv --dsl` | as for PPI++ | `dsl_input.csv` |

**Why PPI++ and DSL.** A common way to correct a detector is to measure
its sensitivity (Se) and specificity (Sp) on an evaluation sample and
adjust the raw rate (Rogan-Gladen). Wording, journal templates and PDF
layouts differ between years, fields and publishers, so Se and Sp from
one set of papers may not hold in another, or in each of the groups
compared, and errors on two items can come together in one paper. PPI++
and DSL do not need them to: the tool runs on every paper, a person
judges a random sample of the same papers, and the difference seen there
corrects the tool's summary. They became known for machine-learning and
LLM predictions, but hold for any automatic output, simple rules too.

- No accuracy threshold is needed. When the rules agree well with people,
  fewer judged papers give the same precision; when they do not, PPI++
  gives them less weight and the interval is about that of the judged
  sample.
- One judged sample serves both: PPI++ for overall rates, a few group
  differences and co-occurrence; DSL for a regression in R, such as a
  trend over many years or several covariates at once.
- Plan the sample first. As a rough guide, judge 100 or more papers for a
  rate, 50 to 100 in each group you want to compare, and 200 or more for
  phi (widths by sample size:
  [statistics.md](statistics.md#how-many-papers-to-judge)). Below 10 judged papers
  in a group, or in any stratum of a group, there is no PPI rate:
  `--strata year --by journal` needs 10 for every year of every journal.
  So draw the sample by the groups you will compare, and use `--dsl` for
  many small groups. `methodtrace workbook --from-batch` draws it
  ([below](#judge-a-random-sample-of-a-batch-run)).

Which one to report:

- **PPI++** (`--reference`): the usual choice, when a person can judge a
  random sample of the mapped papers themselves. It does not need Se and
  Sp and does not assume that the tool is good, but it does need the
  judged papers to be a random sample and the person's values to be
  right. Its interval is approximate (see below), and with a poor tool or
  a rare item it is little or no narrower than that of the judged papers
  alone. With a sample drawn within groups (for example
  the same number of papers per year), add `--strata COLUMN`.
- **Cluster-Robust PPI++** (`--cluster journal`, with `--reference`): when
  the statement is about more than the papers in the table. For example,
  with 2,000 papers from 100 journals:
  - "Of the 2,000 papers we collected, 58% name their funding": the
    `ppi_` columns are enough.
  - "In this field, 58% of papers name their funding": the `cluster_`
    columns. Other journals could have been collected, and papers of one
    journal resemble each other, so the interval must be wider.
    It does not correct for papers collected in a way that does not
    represent the field.
- **Rogan-Gladen** (`--accuracy`): when no random sample of the mapped
  papers is judged, but Se and Sp were measured on another evaluation
  sample. It assumes that Se and Sp carry over to the mapped papers and
  are the same in every group.
- **Raw rate**: to explore. It counts the tool's errors as reporting, so
  it is not a prevalence.
- **DSL** (`--dsl`): for regressions (a rate by year, by journal ...) on
  the same kind of judged sample; fit them in R with the `dsl` package.

- `--reference`: a person's values (1 / 0) for a random sample of the
  papers in the table: a CSV with `paper_id` and the same item columns, by
  hand or from `methodtrace compare ... --reference-table REFERENCE.csv`. Never give tuning papers or papers chosen by hand: the
  tool agrees with tuning papers too well, and its error would be
  hidden.
- `--accuracy`: the output of `methodtrace compare --results` on an
  evaluation sample (not on tuning papers): each item's Se and Sp
  correct its raw rate (Rogan-Gladen), with a 95% interval that includes
  the uncertainty of Se and Sp (Monte Carlo with a fixed seed, so the
  numbers repeat). An item whose Se or Sp was not measured, or with
  Se + Sp not above 1 (no better than chance), gets no corrected rate.
  `item_accuracy.csv` lists Se, Sp and PPV of every item with 95%
  intervals: a wide interval, or a low Se or Sp, is a reason to judge a
  random sample instead. PPV (the share of the tool's "found" that were
  right in the evaluation sample) depends on how common the item was
  there.
- `--known KNOWN.csv` (with `--accuracy`): a table of the same form as
  `--reference`, for mapped papers whose answer is known, above all the
  papers the tool was tuned on: they are counted by their value and only
  the others are corrected.
- `--items`: another items file than the one the batch used. Items
  marked `person_decides: true` in it (e.g. check_analysis_checked,
  q_reflexivity) are named in the notes.
- `--papers` (with `--id-column` if the id column is not `paper_id`) and
  `--by`: rates for each value of a column, e.g. year, period, field or
  journal. A column of the table works too: `--by other_braun_clarke`
  gives rates in papers that cite Braun & Clarke and in those that do
  not.
- `--strict`: tool items counted strictly (use stated in the same
  sentence) instead of leniently.
The output: `rates.csv` (raw rates, and Rogan-Gladen rates with
`--accuracy`; with `--reference` the rates to report are in
`rates_ppi.csv`), `item_accuracy.csv` (with `--accuracy`),
`cooccurrence.csv` (for each
pair of items: papers with both, one or neither, conditional shares,
Jaccard, phi), `cooccurrence.svg` (heat map; hover a cell for its
counts) and `cooccurrence_phi.svg` (below); with `--cooccurrence-by`,
`cooccurrence_by.csv`.
With `--reference`, `rates_ppi.csv` gives each item's rate
by prediction-powered inference: the tool's values on the papers nobody
judged, corrected by how the tool differed from the reference on the
judged ones. It does not assume that Se and Sp carry over from another
sample, but the judged papers must be a random sample of the papers in
the table (not tuning papers). If they were drawn within groups with
different shares (say 20 papers of each year, from years of different
sizes), give that column with `--strata COLUMN` (of `--papers` or of
the table): each group is estimated on its own and the groups are
weighted by their size; without it a simple random sample is assumed.
Papers the batch could not read are left out of every estimate, and a
judged paper whose reference value is unclear or n/a counts as not
judged (the `judged_no_value` column; this assumes such papers are
missing at random). The normal interval is too short when the tool and
the reference disagree on none or only a few of the judged papers, so a
small-sample term, 2 / n^2 for n judged papers, is always added to its
variance (ours, not part of PPI++; see [statistics.md](statistics.md)). In
simulations the 95% interval then held the true rate in about 94% of the
samples or more, small and large corpora alike; with fewer than about
100 judged papers it is wider than it needs to be.
Papers of one journal resemble each other, so for the broader literature
that interval is too narrow. `--cluster journal` (a column of `--papers`
or of the table) adds a rate with a wider interval that allows for it,
in the `cluster_` columns (Cluster-Robust PPI++, Broska & Howes 2026).
It needs enough journals: below 10 effective ones (a journal with many
papers counts for more than its share) there is no interval, and the note
warns when too few of them have the item, or lack it. For the rate among
the papers in the table, use the `ppi_` columns.
With `--reference` and `--by`, `differences_ppi.csv` gives each group's
PPI++ rate minus the first group's, with a 95% interval: compare periods
with it, not by whether two rate intervals overlap. Each group is
corrected by its own judged papers (at least 10), so the tool may be
better in one group than in another. `--dsl` (also with
`--reference`) writes `dsl_input.csv` (one row per paper the batch could
read: reference and tool values, a
`COLUMN_labelled` flag per item that is 1 only when the reference gives
yes or no, `labelled`, `sample_prob`, a `COLUMN_sample_prob` per item,
the `--papers` columns) for regressions with design-based supervised
learning (the `dsl` R package); give `--sample-prob` or
`--sample-prob-column` if the papers were not chosen with equal
probability, or `--strata COLUMN` to use each group's judged share (not
both). `COLUMN_sample_prob` is the chance that the item has a reference
value: `sample_prob` times the share of the judged papers (of the
group, with `--strata`) judged yes or no on it; use it as the sample
probability of an item some judged papers have as unclear or n/a. A
group, or a table, with no judged paper is refused (its probability
would be 0).
With `--accuracy`, the papers of `--known` are counted by their value
and only the others are corrected (the intervals treat the known papers
as a sample too, so they are for the papers behind the table, like the
Wilson intervals). The ids of `--reference` and `--known` are linked to
the table as in compare.py; no paper in common stops, and papers not
linked are counted in a warning. With `--accuracy` and `--by`,
`differences.csv` gives each group's Rogan-Gladen rate minus the first
group's, with an interval in which both groups share the same Se and Sp.
Check that assumption with `methodtrace compare ... --by year --groups
papers_info.csv --group-results groups.csv` on an evaluation sample that
spans the groups: a group whose Se or Sp differs from the first group's
by 0.10 or more, with an interval that leaves out 0, is flagged.
The `ppv` column is the evaluation sample's PPV in every group.
With `--accuracy`, pairs of items that can both be corrected also get
corrected co-occurrence (share with both, conditional shares, phi, with
95% intervals) and a second heat map, `cooccurrence_corrected.svg` (and
`cooccurrence_phi_corrected.svg`); other pairs are left uncorrected
(hatched).
With `--reference`, `cooccurrence_ppi.csv` gives the PPI++ estimates of
each pair instead: the share of papers with both items, the conditional
shares (`b_given_a`, `a_given_b`) and phi, with 95% intervals, and two
heat maps (`cooccurrence_ppi.svg`, `cooccurrence_phi_ppi.svg`); with
`--cooccurrence-by` also `cooccurrence_by_ppi.csv`. It needs at least 10
papers judged on both items (in each stratum). It does not assume that
the tool's errors on the two items are independent, as the correction
with `--accuracy` does. Phi needs many judged papers: with 50 its
interval is about 0.9 wide on average, with 200 about 0.3.
`cooccurrence_phi.svg` shows phi on a diverging scale (blue: together
more often than if independent; red: less), which does not follow each
item's own rate as the share of both does. `--cooccurrence-by
methods_length` (with a batch `papers.csv` as `--papers`) gives the
co-occurrence within thirds of the Methods word count (papers with no
Methods part are "0 no methods", unread papers are left out), since long
Methods report more of everything. `--by` with an item column corrects
only the rated item; use the conditional shares of
`cooccurrence_ppi.csv` (with `--accuracy`: `corrected_b_given_a` in
`cooccurrence.csv`). The pair correction with `--accuracy` assumes that the tool's errors on two items are
independent given whether each item is truly reported; check this on
the evaluation sample with `methodtrace compare ... --pair-errors
pairs.csv` (errors on both items of a pair, observed and expected, and
the papers the tool finds both items in against their expectation, with a
two-sided chance: errors that avoid each other bias the correction too);
add `--strict` to check the columns that `map --strict` corrects. The
Rogan-Gladen rates assume that Se and Sp measured on the evaluation sample
hold for the mapped papers and for every group. Tool items are counted
leniently by default.

## Make a reference standard and compare

Make a workbook to record the reference standard by hand (one row per
paper and item of an items file; by default
`annotation/items_transparency.yaml`):

    methodtrace workbook annotation_data/standard.xlsx paper1.pdf paper2.pdf

For the default profile leave out `--items`; for the others give
`--items items_ts`, `--items items_cerqual` or `--items items_tte`
(and the same `--items` to `upgrade-workbook`; `compare` takes the one
the batch recorded when given `--papers`).

### Judge a random sample of a batch run

For PPI++ and DSL (`map --reference`) the judged papers must be a random
sample of the mapped ones. `--from-batch` draws them from the output
folder of a batch run and makes the workbook:

    methodtrace workbook annotation_data/judged.xlsx --from-batch results/ --sample 100
    methodtrace workbook annotation_data/judged.xlsx --from-batch results/ --sample 20 \
        --strata year --papers papers_info.csv

- The first draws 100 papers, the second 20 from each year (all papers of
  a year with fewer). Give `map` the same `--strata` and `--papers`. The
  column must be in `--papers` (by default the run's `papers.csv`). With
  fewer than 10 papers in a stratum a warning says that there will be no
  PPI rate; join small groups in the column first.
- Papers the batch could not read are not drawn (they are in no estimate).
- The papers are in random order. Judge them in that order, and do not
  leave out or swap any: then the papers done so far are a random sample
  too. The same `--seed` gives the same papers, and a larger `--sample`
  with it starts with the same ones, so you can add papers later.
- `judged_sample.csv` lists the papers with their files, stratum and
  probability of being drawn (`sample_prob`). The workbook says how they
  were drawn, for your Methods section. A workbook that exists already is
  not overwritten.
- Do not look at the tool's results for a paper before you have judged it.

The command prints the two next steps (`compare`, which turns the filled
workbook into reference values, and `map --reference`).

### Keep, compare and move workbooks

Filled workbooks hold your judgements and notes about papers. Keep them in
`annotation_data/`, which is not uploaded to Git.

Compare a filled workbook with the tool's hits (one hits.csv per paper,
named or with paper_id ending in the paper id):

    methodtrace compare annotation_data/standard.xlsx results/hits/*.csv --papers results/papers.csv --out annotation_data/disagreements.csv --results annotation_data/evaluation_results.csv

This prints, for each item, true and false positives and negatives, recall
and precision (tool items twice: lenient and strict; the disagreements file
has a `mode` column). `--results` writes the same table to a CSV: give
that file to `batch --accuracy` / `map --accuracy` (not the disagreements file; a
file without accuracy rows is refused). With `--papers papers.csv` (the
batch run's), papers the batch could not read are left out, as in the
map; without it their empty hits files count as "not found". It also lets
you give the hits of the whole run when the workbook has only a sample of
its papers. Rows the tool marks `negation_suspected` do not count
as found (add `--keep-negated` to count them). With `--supplement-hits
RUN/supplement_hits` (from `batch --supplements`), the supplement
hits of items with `supplements: true` count as found (a PRISMA or
ENTREQ checklist given as a file, a CERQual level in an Evidence
Profile file), as in the batch's table. With
`--by COLUMN --groups GROUPS.csv --group-results OUT.csv`, Se and Sp
are also given for each group of a column (such as year), with the
difference from the first group (see the map's `differences.csv`). "Yes " or "YES" in the
workbook count as yes; other values are listed as warnings. When the items
file changes, move a filled workbook to the new items without losing your work:

    methodtrace upgrade-workbook annotation_data/standard.xlsx annotation_data/standard_new.xlsx

If an item with filled rows was removed from the items file, nothing is
written and the rows are listed; add `--drop` once you have dealt with them.
