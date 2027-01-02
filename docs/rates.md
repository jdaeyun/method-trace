# Rates over many papers: workbook, compare and map

How often is an item reported? The tool answers for every paper, but makes
mistakes. A person judges a random sample of the same papers, and what differs
there corrects the tool's summary of all of them. This page goes through the
steps. The formulas and their assumptions are in [statistics.md](statistics.md).

1. [Choose the estimate](#which-estimate-to-report)
2. [Judge a random sample](#judge-a-random-sample) (`workbook` or `annotate`), alone or with
   [others](#two-or-more-people-agree) (`agree`)
3. [Turn the workbook into reference values](#from-the-workbook-to-reference-values) (`compare`)
4. [Make the map](#make-the-map) (`map`): rates, [differences between
   groups](#groups-and-strata), [co-occurrence](#items-reported-together)

At the end: [without a random sample](#without-a-random-sample),
[all options](#all-options-of-map), [all output files](#all-output-files-of-map)
and [more on workbooks](#more-on-workbooks).

## Which estimate to report

| Estimate | Use it when | Options | Result in |
|---|---|---|---|
| **PPI++** (prediction-powered inference) | a person can judge a random sample of the mapped papers: the usual choice | `--reference` | `rates_ppi.csv`, `ppi_` columns |
| **Cluster-Robust PPI++** | the same, and the statement is about more than the papers in the table; needs many journals | `--reference --cluster journal` | `rates_ppi.csv`, `cluster_` columns |
| **DSL** (design-based supervised learning) | the same, for regressions: a trend over many years, several covariates | `--reference --dsl` | `dsl_input.csv`, for the R package `dsl` |
| **Rogan-Gladen** | no such sample can be judged, but Se and Sp were measured on other papers | `--accuracy` | `rates.csv`, `corrected_` columns |
| **Raw rate** | to explore only: it counts the tool's errors as reporting | none | `rates.csv`, `raw_` columns |

One judged sample serves PPI++, Cluster-Robust PPI++ and DSL.

**PPI++ or Cluster-Robust PPI++?** Take 2,000 papers from 100 journals:

- "Of the 2,000 papers we collected, 58% name their funding": the `ppi_`
  columns.
- "In this field, 58% of papers name their funding": the `cluster_` columns.
  Other journals could have been collected, and papers of one journal
  resemble each other, so the interval must be wider. It does not correct for
  papers collected in a way that does not represent the field.

**Why not Rogan-Gladen first?** It assumes that the sensitivity (Se) and
specificity (Sp) measured on some papers hold for others, and in every group.
Wording, journal templates and PDF layouts differ between years, fields and
publishers, so they may not. PPI++ and DSL do not need this, and no accuracy
threshold either: when the tool agrees well with people, fewer judged papers
give the same precision; when it does not, PPI++ gives it less weight, and the
interval is about that of the judged papers alone. They became known for
machine-learning and LLM predictions, but hold for any automatic output, simple
rules too. What they do need is a random sample, and judgements that are right.

## Judge a random sample

`workbook --from-batch` draws the papers from the output folder of a batch run
and makes a workbook with one row per paper and item:

    methodtrace workbook annotation_data/judged.xlsx --from-batch results/ --sample 100

**How many?** As a rough guide
([table](statistics.md#how-many-papers-to-judge)):

| For | Judged papers |
|---|---|
| a rate | 100 or more |
| a difference between two groups | 50 to 100 in each group |
| phi (items reported together) | 200 or more |

Below 10 judged papers in a group there is no PPI rate.

**To compare groups**, draw the same number from each:

    methodtrace workbook annotation_data/judged.xlsx --from-batch results/ --sample 20 \
        --strata year --papers papers_info.csv

This draws 20 papers from each year (all papers of a year with fewer). The
column must be in `--papers` (by default the run's `papers.csv`). Give `map` the
same `--strata` and `--papers`. A stratum with fewer than 10 judged papers gives
no PPI rate, and a warning says so: join small groups in the column first.

**Rules for judging** (for the people you ask there is a page of its own: [judging.md](judging.md))

- Do not look at the tool's results for a paper before you have judged it.
- Judge the papers in the order given, and do not leave out or swap any. The
  order is random, so the papers done so far are a random sample too.
- To add papers later, use the same `--seed` and a larger `--sample`: it starts
  with the same papers.

Papers the batch could not read are not drawn; they are in no estimate.
`judged_sample.csv` lists the papers with their files, stratum and probability
of being drawn (`sample_prob`). The workbook says how they were drawn, for your
Methods section. A workbook that exists already is not overwritten.

### In the browser, beside the paper

`annotate` is another way to do the same. It takes the options of `workbook` above and
shows each paper beside the items with their definitions:

    methodtrace annotate annotation_data/judged.csv --from-batch results/ --sample 100 --annotator AB

- Every answer is written to `judged.csv` at once. `compare` reads this file
  in place of a workbook. It needs no openpyxl.
- Stop with Ctrl+C. To go on, give the file alone: `methodtrace annotate annotation_data/judged.csv`.
  The page opens at the first paper that is not done.
- To note the evidence, select the words in the paper and press the button beside them, or `e`.
  They go to the item with the blue frame, with their page (for XML, their heading). Words
  selected later are added after "[...]".
- With "yes", the page number (for XML, the heading) at which you are reading is
  filled in, if the field is empty. Correct it if the evidence is elsewhere.
- If the items file has an item on [eligibility](#eligible-papers-only---eligible), answer it first. "No" there
  ends the paper: the other items turn grey.
- "No" and "n/a" ask for a comment only. "Unclear" needs one: without it the paper is marked "why?" in the
  list. You can still go on.
- Keys: `y`, `n`, `u`, `a` (n/a) answer the item with the blue frame; `j` and `k` go to the next
  and the previous item.
- "Find in the paper" (Ctrl+F) looks for words in a PDF, also for words broken at a line end.
  It finds nothing in a scan without text.

The page has nothing of what the tool found, nor how the tool looks for an item.
It is for judging; to look at the tool's results use the
[viewer](batch.md).

| Option | Use |
|---|---|
| papers or folders in place of `--from-batch` | judge papers you name |
| `--items items_ts` | the items of another profile (with `--from-batch`: the ones the batch used) |
| `--annotator NAME` | written beside each answer. For a second person use [another file](#two-or-more-people-agree) |
| `--folder FOLDER` | look here for papers that have moved since the start, by their names, or by their ids when the file names none (the final answers of two workbooks) |
| `--no-browser`, `--port N` | only print the address; use this port |
| `--html PAGE.html`, `--task TASK.json` | a page for someone without Python ([below](#someone-without-python)) |

The page comes from a small server that answers only your own computer, at the address
it prints. The papers stay where they are, and the page can send nothing elsewhere. If another program
changes the file, or holds it open (Excel does on Windows), the page says that
the answer is not saved. Close the other program and try again; after a change, start `annotate` again.

### Someone without Python

`--html` writes the same page to one file:

    methodtrace annotate annotation_data/sample.csv --from-batch results/ --sample 100 --html judge.html

1. Give the person `judge.html` and the papers. The papers are not in the file: share
   only those you may share, or let the person get their own copies.
2. They open the file in a browser, write their name or initials, choose the folder
   with the papers and judge. Papers are found by their contents (SHA-256), whatever their
   name. Else the paper with the right name is shown, with a warning that it is another file.
3. They press "Save CSV" and send you the file, for example `judge_AB.csv`.
4. Give it to `compare` in place of a workbook.

The answers are kept in that browser until then. A browser can forget them (private windows
do), so save the CSV now and then. "Open CSV..." goes on from one, also on another computer; of two
answers to the same item it keeps the newer. An answer to an item whose definition was another one
then is taken with a note in its comment: check it. The folder has to be chosen again each time the page is opened.

`sample.csv` stays empty: it is the list of the papers and items. To have a second
person judge the same papers, write a page from it again (`methodtrace annotate
annotation_data/sample.csv --html judge2.html`). A page never has the answers of the file it is made from,
so the two do not see each other's.

**The page on the web site.** Mail programs often stop HTML files. Then write a task file with
`--task judge.json` (with or without `--html`) and send it with the address
<https://jdaeyun.github.io/method-trace/annotate/>. The person opens the task file there; the rest is the same.
The task file has the list of the papers and the items. The page sends nothing: the task, the papers and the
answers stay on that computer. The site has the page of the latest release, so make the task with that release;
a task made by a newer version may be refused.

### Two or more people: `agree`

The correction can only be as good as the judgements. When two or more people judge the same papers without
seeing each other's answers, you can report how far they agree, and what they disagree on shows where a
definition is not clear.

1. **Each judges alone**, in a file of their own with the same items: pages made from one list
   ([above](#someone-without-python)), or workbooks.
2. **Before they talk**, compare the files:

       methodtrace agree judge_AB.csv judge_CD.csv --out agreement.csv --final annotation_data/final.csv --folder papers/

3. **Settle the rest together**: `methodtrace annotate annotation_data/final.csv --annotator "AB + CD"`. The page shows
   only the papers and items still to settle, with what each had said. Give the final answer, or
   take one over with its evidence. With `--html` it is one file again, for people without Python.
4. **Give `final.csv` to `compare`** in place of a workbook. It warns of what is not settled yet, and until all is, it writes no reference
   table and no file with the errors of the tool (`--results`, `--pair-errors`, `--group-results`): an answer left out because two people differ on it is not missing at random. To leave these out all the same, add `--allow-unsettled`.

`agreement.csv` has a row for each item and each two people:

| Column | Meaning |
|---|---|
| `judged`, `unclear_or_na`, `papers` | papers both answered; those with an "unclear" or "n/a"; the others, on which the numbers are based. In a row `all`: papers two or more answered; those with an "unclear" or "n/a" of anyone; those with two or more yes / no answers. A paper can be in both of the last two |
| `both_yes`, `first_only`, `second_only`, `both_no` | the counts. If one of the two says yes much more often, they read the definition differently |
| `agreement` | share of papers with the same answer |
| `kappa` | Cohen's kappa: agreement beyond chance (1 full, 0 chance only) |
| `alpha` | Krippendorff's alpha: the same idea, for any number of people |
| `agreement_yes`, `agreement_no` | agreement on "yes" and on "no" by themselves |

Each has a 95% interval. Tool items have a second row, `strict`: yes only with the use stated. Items that ask for a
number have a second row, `number` ([more](#judge-numbers)).

- **Do not go by kappa alone.** For an item that few papers report it is low although the
  two almost always agree: with 1 paper both call yes, 3 on which they differ and 96 both call no, the agreement is 0.97 and kappa
  0.39. `agreement_yes` (0.40) shows that the trouble is with the yes. Report these with the counts.
- **Three or more people**: Cohen's kappa is for two only. A row `all` comes first, with alpha over all of them. Not everybody has to
  judge every paper: three people can share the papers so that each has two judges. Its agreement is that of all
  pairs of answers to the same paper, without an interval.
- **Only a part judged twice** is fine too. Draw that part at random, say so, and give its size. The
  papers of one person are taken over into `final.csv`.
- **Unclear answers** are counted apart, and have to be settled when two or more people judged the paper.
- **An answer left out** by one of them has to be settled too, also when nobody else judged the paper.
- With an item on [eligibility](#eligible-papers-only---eligible), the other items are compared in the papers both call eligible.

In `final.csv`, `settled_by` says how each answer became final: `agreement` (all who judged the paper gave it),
`one person` (nobody else judged the paper) or `discussion`. Nothing is decided by majority: with two against one, the
one may have seen what the others missed. The columns `person1_...`, `person2_...` hold what each had said, so the file
shows what was changed. The files of the people are not changed: keep them.

| Option | Use |
|---|---|
| `--out FILE` | the numbers with all counts; without it only a short table is printed |
| `--final FILE` | start the file of the final answers |
| `--folder FOLDER` | with `--final`: where the papers are. Files saved by a page without Python have only their names |
| `--items ITEMS` | the items file, for other items than the transparency ones: a workbook does not say which file it was made with, and a file saved by a page without Python has only its name |

If the definitions of an item differ between the files, a warning names it: the people did not answer the same
question. The formulas are in [statistics.md](statistics.md#7-agreement-between-annotators-annotationagreepy).

## From the workbook to reference values

    methodtrace compare annotation_data/judged.xlsx results/hits/*.csv \
        --papers results/papers.csv --reference-table annotation_data/judged_reference.csv

`judged_reference.csv` has `paper_id` and a column of 1 / 0 for each item.
The command also prints how often the tool was right on these papers
([more](#more-on-workbooks)). `workbook --from-batch` prints this command and the
next one with your file names.

You can also write the file by hand. Never give papers that the tool was tuned
on, or papers chosen by hand: the tool agrees with tuning papers too well, and
its error would be hidden.

## Make the map

    methodtrace map results/paper_item_table.csv --out map/ \
        --reference annotation_data/judged_reference.csv

The rates to report are in `rates_ppi.csv`:

| Column | Content |
|---|---|
| `ppi_rate`, `ppi_ci_low`, `ppi_ci_high` | the rate and its 95% interval |
| `judged`, `tool_only` | papers judged, and papers with the tool's value only |
| `judged_no_value` | judged papers whose value is unclear or n/a. They count as not judged, which assumes that they are missing at random |
| `sample_rate` and its interval | the judged papers alone, for comparison |
| `gain` | about how many times more judged papers would have been needed without the tool; below 1 the judged papers alone do better |
| `cluster_` columns | [Cluster-Robust PPI++](#the-broader-literature---cluster) |
| `note` | assumptions and warnings |

The interval is approximate. The usual one is too short when the tool and the
person disagree on none or only a few of the judged papers, so a small-sample
term, 2 / n^2 for n judged papers, is always added to its variance (ours, not
part of PPI++). In simulations the 95% interval then held the true rate in about
94% of the samples or more, small and large corpora alike; with fewer than about
100 judged papers it is wider than it needs to be. With a poor tool or a rare
item it is little or no narrower than that of the judged papers alone.

Papers the batch could not read are left out of every estimate.

### Figures

With `--reference`, `map` also draws the rates, as SVG files for a paper or a slide:

- `rates_ppi.svg`: the rate of each item with its 95% interval. The hollow
  dots are the judged papers alone.
- `rates_ppi_by_COLUMN.svg` (with `--by`): one small chart per item, with the groups
  side by side: the years, for example. Groups are drawn in the order of `rates_ppi.csv`,
  at equal distances, also when a year is missing.
- `differences_ppi_by_COLUMN.svg` (with `--by`): each group minus the first one.

Every number in them is in `rates_ppi.csv` and `differences_ppi.csv`. A group
without an estimate has a dash; open the file in a browser and point at it to
read why. There is no figure for more than 40 groups. Any SVG editor, such as
Inkscape, can change a label or save the figure as PDF.

### What to report about the run

Two files are for the Methods section or a supplement:

- `paper_flow.csv`: how many papers there are at each step: in the table, not read, there twice, kept by
  `--eligible`, judged, and judged without a value. With `--strata` also for each
  stratum. It starts with the table: how many papers a search found, and how many
  you left out by hand, is yours to add (in a PRISMA flow diagram, for example).
- `map_run.json`: the options, the versions, the SHA-256 of the input files, and
  the messages of the command. `batch` writes the same as `batch_run.json`.
  Files are named without their folder. There is no date in it, so that the same
  run gives the same file.

### The answers of an LLM or another tool

The table does not have to come from `methodtrace batch`. Any CSV with a
column `paper_id` and one column of 1 / 0 per item will do. For example
`llm.csv` has a row for every paper, and `judged.csv` has a person's answers for
a random sample of them:

    llm.csv                        judged.csv

    paper_id,two_coders            paper_id,two_coders
    smith2021,1                    smith2021,1
    lopez2022,0                    lopez2022,1
    chen2020,1
    ...                            ...

    methodtrace map llm.csv --reference judged.csv --out map/

- An empty cell means no answer: the paper is left out for that item.
- In place of 1 / 0 a column may hold scores from 0 to 1, such as an LLM's
  probability of "yes" or the share of "yes" in five runs. With `--reference` the
  intervals are then often a little narrower (3 to 5% in simulations). The
  person's values stay 1 / 0.

More on this, and the conditions: [parsed_papers.md](parsed_papers.md).

### Groups and strata

`--by COLUMN` gives rates for each value of a column, such as year, period, field
or journal. The column is in `--papers` or in the table itself (for papers read from XML, the
run's [`papers.csv`](batch.md#title-doi-year-and-papers-that-are-there-twice) has `year` and `journal`; for
PDFs, [look them up by DOI](corpus.md#look-up-the-year-and-journal-of-pdfs)): `--by
other_braun_clarke` gives rates in papers that cite Braun & Clarke and in those
that do not.

    methodtrace map results/paper_item_table.csv --out map/ \
        --reference annotation_data/judged_reference.csv --papers papers_info.csv --by year

- **To compare groups, use `differences_ppi.csv`**: each group's rate minus the
  first group's, with a 95% interval. Do not judge by whether two rate intervals
  overlap. Each group is corrected by its own judged papers (at least 10), so the
  tool may be better in one group than in another.
- **If the sample was drawn within groups** (say 20 papers of each year, from
  years of different sizes), add `--strata COLUMN`. Each group is then estimated on
  its own and weighted by its size. The interval takes into account that another
  sample of papers would have other shares of each group. Without it a simple random sample is assumed. If the judged
  papers are spread over the groups of a `--by` column much more unevenly than a random draw gives, a warning says so (papers that the tool could not read are not counted).
- **`--strata` with `--by`** needs 10 judged papers in every stratum of every
  group: `--strata year --by journal` needs them for every year of every journal.
  For many small groups use [`--dsl`](#regressions---dsl).

### Eligible papers only: `--eligible`

A search finds papers that are not in your study: reviews, letters, papers on another
topic. When a filter (words in the title and abstract, an article type, a profile of your own) sorts them,
it makes errors in both directions: papers it keeps are not eligible, and eligible
ones are among those it leaves out. So a person says of each judged paper, kept or left out, whether
it is eligible, and `--eligible` gives the rates among the eligible papers only.

1. **Add an item to your items file**, with your definition and `eligibility: true`. Only one item can have it, and it needs no
   `match`:

       - id: eligible
         group: screening
         label: The paper is eligible
         reported_if: The paper reports an experiment in which people drink tea.
         not_if: Reviews, letters and protocols.
         status: active
         eligibility: true

2. **Run `batch` on all papers of the search**, also on those the filter leaves out.
3. **Write the filter's result** (1 kept, 0 left out) for every paper into a column with the name of that item,
   here `eligible`, in `papers_info.csv`.
4. **Draw from both parts**:

       methodtrace workbook annotation_data/judged.xlsx --from-batch results/ --sample 150 \
           --strata eligible --papers papers_info.csv --items my_items.yaml

   Who judges must not see which part a paper is from. The item on eligibility is judged first. If it is "no",
   the paper is done: leave its other items empty. `annotate` does this for you.
5. **Make the map**, after `compare --reference-table reference.csv`:

       methodtrace map results/paper_item_table.csv --out map/ --reference reference.csv \
           --strata eligible --papers papers_info.csv --items my_items.yaml --eligible eligible

`rates_ppi.csv` and `differences_ppi.csv` are then about the eligible papers, wherever the filter put them.
`judged_eligible` counts those judged, and `eligible_share` is their share of all papers. At least 10
judged papers must be eligible and have a yes or no for the item, in each group too. `rates.csv` and `cooccurrence.csv` count what the tool
found in the papers the filter kept, without correction. There is no `cooccurrence_ppi.csv`.

`screening.csv` says how good the filter was. For it alone, a reference with only the column on eligibility is enough:

| `measure` | Meaning |
|---|---|
| `kept_eligible` | share of eligible papers among those it kept |
| `left_out_eligible` | share of eligible papers among those it left out |
| `missed` | number of eligible papers among those it left out |
| `found` | share of all eligible papers that it kept (its sensitivity, or recall) |

Read the intervals, not only the values. If 0 of 300 judged papers are eligible among 8,000 left out,
up to 94 may still have been missed. A filter that misses many papers does not bias the rates, but makes them less
precise: each eligible paper found among those left out stands for many.

- Without a filter, judge a simple random sample of all papers and leave out `--strata`. The
  rates are still among the eligible papers, and there is no `screening.csv`.
- With `--strata` by another column (a year), the rates are right too. `screening.csv` then has no values
  when the papers kept, or those left out, are in more than one stratum.
- The filter should not use the items you measure. If it keeps papers *because* they
  name their funding, it mostly finds eligible papers that do, and the judged ones among the rest have to
  carry the correction.
- With `--cluster` there is also the rate among the eligible papers of the
  [broader literature](#the-broader-literature---cluster). It cannot be used with `--dsl` or `--accuracy`.

The formulas are in [statistics.md](statistics.md#rates-among-the-eligible-papers-ppi_among---eligible).

### The broader literature: `--cluster`

`--cluster journal` (a column of `--papers` or of the table) adds a rate with a
wider interval in the `cluster_` columns (Cluster-Robust PPI++, Broska & Howes
2026), because papers of one journal resemble each other. It needs enough
journals: below 10 effective ones (a journal with many papers counts for more
than its share) there is no interval, and the note warns when too few of them
have the item, or lack it. It goes with `--eligible` and `--numbers` too; `screening.csv`, `share_with_number` and
the co-occurrence are for the papers in the table only.

### Items reported together

For each pair of items the map gives the share of papers with both, the
conditional shares (`b_given_a`, `a_given_b`) and phi. Phi is 0 when two items are
independent; unlike the share of both, it does not follow each item's own rate.

- `cooccurrence.csv` has the tool's own counts. They hold its errors.
- **`cooccurrence_ppi.csv`** (with `--reference`) has the PPI++ estimates with 95%
  intervals: report these. It needs at least 10 papers judged on both items (in each
  stratum), and does not assume that the tool's errors on the two items are
  independent. Phi needs many judged papers, above all for rare items. In a
  simulation with 2,000 papers the interval was about 0.5 wide with 50 judged papers
  and 0.2 with 200 when about half of the papers had each item, but more than 1 and
  0.3 to 0.4 when 10 to 20% had it.
- The heat maps (`.svg`) show the same; hover a cell for its counts. For phi, blue
  means together more often than if independent, red less.

`--cooccurrence-by COLUMN` gives the co-occurrence within each value of a column.
Long Methods report more of everything, so `--cooccurrence-by methods_length` (with
a batch `papers.csv` as `--papers`) does it within thirds of the Methods word count
(papers with no Methods part are "0 no methods").

`--by` with an item column corrects only the item that is rated, not the one that
makes the groups: use the conditional shares of `cooccurrence_ppi.csv` instead (with
`--accuracy`: `corrected_b_given_a` in `cooccurrence.csv`).

### Means of numbers: `--numbers`

For a number that papers report, such as I², instead of yes / no:

```
methodtrace map results/paper_values.csv --out map --numbers \
    --reference reference.csv --papers papers.csv --by period
```

The table is the [`paper_values.csv`](tables.md#one-number-per-paper-paper_valuescsv)
of a batch run, or the answers of another tool: `paper_id` and one column
per number. A cell is a number, `none` (the paper gives none) or empty
(no answer). The reference has the same form: for a random sample of the
papers, a person writes the number by the same rule as the tool, or
`none`. Judge the papers without a number too. The browser page and the workbook
[can ask for a number](#judge-numbers), or write this file yourself.

- `means.csv`: the tool's own numbers (papers, papers with a number, mean,
  sd, median, smallest, largest), without a correction.
- `means_ppi.csv` (with `--reference`): the mean by PPI++ with a 95%
  interval, next to that of the judged papers alone (`sample_mean`).
  Report this one. `share_with_number` is the share of the papers that give the number, by PPI++ with its interval.
  With `--cluster`, the `cluster_` columns have the mean for the [broader literature](#the-broader-literature---cluster).
- `mean_differences_ppi.csv` (with `--by`): each group's mean minus that of
  the first group.
- `means_ppi_by_COLUMN.svg` (with `--by`): the means as a [figure](#figures). Each
  number has its own axis.
- `number_errors.csv` (with `--reference`): the judged papers in which the tool
  gives another number than the person, misses one, or gives one that is not in the
  paper. When `values.csv` of the batch run is next to the table, the
  sentence of the tool's number is there too.

Use `number_errors.csv` to understand the errors and to find slips of the person. When you
change the profile after reading it, these papers can no longer be the
reference: the tool is now better on them than on the others. Judge a new
sample.

Each mean is that of the papers that give a number. At least 10 judged
papers with a number are needed in every group, and 10 judged papers in
every stratum (`--strata`). An interval can reach beyond the possible values
(an I² below 0), as the usual interval of a mean can. `--papers`, `--by`, `--strata` and `--cluster` work as for
rates; the other options do not go with `--numbers`.

Do not use it for numbers with a few very large values, such as sample
sizes: with few judged papers the interval of a mean is then too narrow,
with or without a tool. The method is in
[statistics.md](statistics.md#means-of-numbers-ppi_number---numbers).

#### Judge numbers

1. **Add an item to your items file**, with `kind: number`. Its `id` is the name of the number in
   the profile, which is the column in `paper_values.csv`. Say exactly which number is meant, by the same rule as the profile:

       - id: I2
         kind: number
         label: I2 of the main meta-analysis
         reported_if: The abstract or, if not there, the results give it. Take the first one, in percent.
         not_if: Only a cut-off is given ("I2 > 50% was high").
         status: active

2. **Judge** with `annotate` or `workbook` [as usual](#judge-a-random-sample). The answer is
   yes with the number, or no when the paper gives none. A file can ask for numbers and yes / no items. The number is
   written without a unit or % sign and with a point for the decimals (48.5).
3. **Two or more people**: `agree` gives such an item two rows: `all`, whether the
   paper gives a number, and `number`, over the papers in which both gave one: how often it was the same, and
   Krippendorff's alpha for numbers. A number that is not the same is settled together, also 60 against 60.5.
4. **Compare** with the tool, and write the reference:

       methodtrace compare annotation_data/judged.csv --papers results/papers.csv --items my_items.yaml \
           --values results/paper_values.csv --reference-numbers annotation_data/judged_numbers.csv

   It prints how often the tool gave the same number. With yes / no items in the same file, give the hits
   files too. `--out` lists the papers in which they differ.
5. **`map --numbers --reference annotation_data/judged_numbers.csv`** gives the means.

With an item on [eligibility](#eligible-papers-only---eligible), a paper judged not eligible has `none` in the
reference. The means are then those of the eligible papers that give a number: what the tool finds in
other papers is taken out like any number that should not be there.

### Regressions: `--dsl`

`--dsl` (with `--reference`) writes `dsl_input.csv` for regressions with
design-based supervised learning; fit them in R with the `dsl` package. It has one
row per paper the batch could read, with the `--papers` columns and:

| Column | Content |
|---|---|
| `ITEM`, `ITEM_pred` | the person's and the tool's value |
| `labelled`, `ITEM_labelled` | whether the paper was judged, and judged yes or no on this item |
| `sample_prob` | the paper's probability of being judged |
| `ITEM_sample_prob` | the chance that the item has a reference value: `sample_prob` times the share of the judged papers (of the group, with `--strata`) judged yes or no on it. Use it for an item that some judged papers have as unclear or n/a |

If the papers were not chosen with equal probability, give `--strata COLUMN` to use
each group's judged share, or `--sample-prob` / `--sample-prob-column` (not both). A
group, or a table, with no judged paper is refused: its probability would be 0.

In R, with an item called `ITEM` and a trend over the column `year` of `--papers`:

```r
# remotes::install_github("naoki-egami/dsl")
library(dsl)
d <- read.csv("map/dsl_input.csv", fileEncoding = "UTF-8-BOM")
fit <- dsl(model = "lm", formula = ITEM ~ year,        # or model = "logit"
           predicted_var = "ITEM", prediction = "ITEM_pred",
           labeled = "ITEM_labelled", sample_prob = "ITEM_sample_prob",
           data = d)
summary(fit)
```

- Give `ITEM_labelled` and `ITEM_sample_prob`, not `labelled` and `sample_prob`. With a judged paper that has
  "unclear" for the item, `labelled` stops with an error, but `sample_prob` can give a wrong result without one:
  when the papers were judged by strata and "unclear" is more common in some of them.
- Without `sample_prob`, `dsl` takes all papers as equally likely to be judged. That is wrong with strata that were
  judged at different rates.
- Two items in one regression (`predicted_var = c("A", "B")`): a paper counts as judged only when both have a value, and
  `dsl` stops when only one has. Empty both first: `d[is.na(d$A) | is.na(d$B), c("A", "B")] <- NA`, and leave out
  `labeled`. The probability is then that of having both values. With a simple random sample `sample_prob` can be left
  out; with strata in a column `STRATUM` it is `d$both_prob <- ave(as.numeric(!is.na(d$A)), addNA(d$STRATUM))`
  (`addNA` keeps papers with an empty `STRATUM` as a stratum of their own, as `map` does). Every stratum needs a judged
  paper with both values: without one its probability is 0, and `dsl` stops.
- `cluster = "journal"` gives standard errors for papers grouped by a column of `--papers`.

## Without a random sample

With Se and Sp from another evaluation sample, `--accuracy` corrects the raw rates
(Rogan-Gladen):

    methodtrace compare annotation_data/standard.xlsx results_eval/hits/*.csv \
        --papers results_eval/papers.csv --results annotation_data/evaluation_results.csv
    methodtrace map results/paper_item_table.csv --out map/ \
        --accuracy annotation_data/evaluation_results.csv

The evaluation papers must not be those the tool was tuned on. The interval includes
the uncertainty of Se and Sp (Monte Carlo with a fixed seed, so the numbers repeat).
An item whose Se or Sp was not measured, or with Se + Sp not above 1 (no better than
chance), gets no corrected rate. `item_accuracy.csv` lists Se, Sp and PPV of every
item with 95% intervals: a wide interval, or a low Se or Sp, is a reason to judge a
random sample instead. PPV, the share of the tool's "found" that were right,
depends on how common the item was in the evaluation sample; the `ppv` column has
that value in every group.

Check the assumptions on the evaluation sample, and state them next to the results:

| Assumption | Matters for | Check |
|---|---|---|
| Se and Sp hold for the mapped papers | every rate | none from these papers: judge a random sample instead |
| they are the same in every group | `differences.csv` (each group's rate minus the first group's) | `compare ... --by year --groups papers_info.csv --group-results groups.csv`, on a sample that spans the groups. A group is flagged when its Se or Sp differs from the first group's by 0.10 or more, with an interval that leaves out 0 |
| errors on two items are independent, given what is truly reported | the `corrected_` columns of `cooccurrence.csv` | `compare ... --pair-errors pairs.csv`: errors on both items, and papers the tool finds both in, observed and expected, with a chance for each. Errors that avoid each other bias the correction too. Add `--strict` for the columns that `map --strict` corrects |

Only pairs of items that can both be corrected get a corrected co-occurrence; the
others are hatched in the heat maps.

**`--known KNOWN.csv`**: a table of the same form as `--reference`, for mapped papers
whose answer is known, above all those the tool was tuned on. They are counted by
their value, and only the others are corrected. The intervals treat the known papers
as a sample too, so they are for the papers behind the table, like the Wilson
intervals.

## All options of map

| Option | Use |
|---|---|
| `--reference FILE` | a person's values for a random sample of the mapped papers |
| `--strata COLUMN` | the sample was drawn within the values of this column |
| `--eligible COLUMN` | rates among the eligible papers only: the column of `--reference` that says which are |
| `--cluster COLUMN` | also a rate for the broader literature; the column groups papers that resemble each other |
| `--dsl` | also write the input for regressions |
| `--sample-prob P`, `--sample-prob-column COLUMN` | with `--dsl`: the papers' probability of being judged |
| `--accuracy FILE` | Se and Sp from an evaluation sample (`compare --results`) |
| `--known FILE` | with `--accuracy`: values that are known |
| `--papers FILE`, `--id-column NAME` | a table with one row per paper and the columns for groups; the name of its id column if it is not `paper_id` |
| `--by COLUMN` | rates in each group; can be repeated |
| `--cooccurrence-by COLUMN` | co-occurrence in each group; can be repeated |
| `--numbers` | the table holds numbers, not 1 / 0: [means](#means-of-numbers---numbers). Goes with `--reference`, `--strata`, `--cluster`, `--papers`, `--id-column` and `--by` only |
| `--strict` | tool items count only when the use is stated in the same sentence. Without it they are counted leniently |
| `--items FILE` | another items file than the one the batch used. Items marked `person_decides: true` in it are named in the notes |
| `--seed`, `--draws` | the seed and number of Monte Carlo draws (`--accuracy`) |

The ids of `--reference` and `--known` are linked to those of the table as in
`compare`. No paper in common stops, and papers not linked are counted in a warning.

## All output files of map

With `--numbers` there are only the files of [Means of numbers](#means-of-numbers---numbers), `paper_flow.csv` and
`map_run.json`.

| File | Written with | Content |
|---|---|---|
| `paper_flow.csv`, `map_run.json` | always | [what to report about the run](#what-to-report-about-the-run) |
| `rates_ppi.svg`, `rates_ppi_by_COLUMN.svg`, `differences_ppi_by_COLUMN.svg` | `--reference`, the last two with `--by` | [figures](#figures) |
| `rates.csv` | always | raw rates (Wilson interval); with `--accuracy` also the corrected ones |
| `rates_ppi.csv` | `--reference` | PPI++ rates |
| `differences_ppi.csv` | `--reference --by` | differences between groups, PPI++ |
| `screening.csv` | `--reference --eligible`, with the filter's result for all papers | how many eligible papers the filter kept and missed |
| `dsl_input.csv` | `--reference --dsl` | input for the R package `dsl` |
| `item_accuracy.csv` | `--accuracy` | Se, Sp and PPV of each item |
| `differences.csv` | `--accuracy --by` | differences between groups, Rogan-Gladen, with the same Se and Sp in both |
| `cooccurrence.csv` | always | for each pair: papers with both, one or neither, conditional shares, Jaccard, phi; with `--accuracy` also corrected |
| `cooccurrence.svg`, `cooccurrence_phi.svg` | always | heat maps of the tool's counts |
| `cooccurrence_ppi.csv`, `cooccurrence_ppi.svg`, `cooccurrence_phi_ppi.svg` | `--reference` (not with `--eligible`) | PPI++ estimates of each pair, and their heat maps |
| `cooccurrence_corrected.svg`, `cooccurrence_phi_corrected.svg` | `--accuracy` | heat maps of the corrected pairs |
| `cooccurrence_by.csv`, `cooccurrence_by_ppi.csv` | `--cooccurrence-by` (the second also needs `--reference`, not with `--eligible`) | co-occurrence in each group |

## More on workbooks

Filled workbooks hold your judgements and notes about papers. Keep them in
`annotation_data/`, which is not uploaded to Git.

**A workbook for papers you name**, for example an evaluation sample:

    methodtrace workbook annotation_data/standard.xlsx paper1.pdf paper2.pdf

It has the items of `annotation/items_transparency.yaml`. For another profile give
`--items items_ts`, `--items items_cerqual` or `--items items_tte`, and the same to
`upgrade-workbook`; `compare` takes the one the batch recorded when given `--papers`.

**See where the tool was wrong**:

    methodtrace compare annotation_data/standard.xlsx results/hits/*.csv --papers results/papers.csv \
        --out annotation_data/disagreements.csv --results annotation_data/evaluation_results.csv

The file can also be the CSV of [`annotate`](#in-the-browser-beside-the-paper).
This prints true and false positives and negatives, recall and precision for each
item (tool items twice: lenient and strict). The hits files are linked by their name
or a `paper_id` that ends in the paper id. "Yes " or "YES" in the workbook count as
yes; other values are listed as warnings.

| Option | Use |
|---|---|
| `--papers papers.csv` | the batch run's: papers it could not read are left out, as in the map. Without it their empty hits files count as "not found". You can then also give the hits of the whole run when the workbook has only a sample of its papers |
| `--reference-table FILE` | the person's values, for `map --reference` |
| `--results FILE` | the table of results, for `batch --accuracy` and `map --accuracy` (the disagreements file is refused there) |
| `--out FILE` | the disagreements, one by one (column `mode`: lenient or strict) |
| `--keep-negated` | count rows marked `negation_suspected` as found |
| `--supplement-hits RUN/supplement_hits` | from `batch --supplements`: hits in supplements count for items with `supplements: true`, as in the batch's table (a PRISMA or ENTREQ checklist given as a file, a CERQual level in an Evidence Profile file) |
| `--by`, `--groups`, `--group-results` | Se and Sp in each group ([above](#without-a-random-sample)) |
| `--pair-errors FILE`, `--strict` | errors on two items together ([above](#without-a-random-sample)) |

**When the items file changes**, move a filled workbook, or a CSV of `annotate`, to the new items
without losing your work:

    methodtrace upgrade-workbook annotation_data/standard.xlsx annotation_data/standard_new.xlsx
    methodtrace upgrade-workbook annotation_data/judged.csv annotation_data/judged_new.csv

The answers are copied. Where the definition of an item has changed, the comment says so: check those
rows. If an item with filled rows was removed from the items file, nothing is written and
the rows are listed; add `--drop` once you have dealt with them.
