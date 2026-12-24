# Try it: four made-up papers

The four papers in `papers/` are **made up** qualitative evidence
syntheses, so this example uses the `thematic_synthesis` profile and its
items file (`items_ts`; the default profile is `transparency`, and this one is on
hold, see the main README). `batch`
records the items file in `out/papers.csv`, so `compare`, `map` and
`export` find it; only `workbook` needs `--items items_ts`.
They were written for this
example and are not real studies; no text is copied from real papers.
`reference.yaml` holds made-up reference values: what a person who read
each paper would record. The numbers you get here show how the steps fit
together. They say nothing about the tool's accuracy on real papers.

| paper | what it shows |
|---|---|
| example_a | A full report: registration, ENTREQ, EndNote, Rayyan, CASP, NVivo, the three stages, GRADE-CERQual, two reviewers and a third. NVivo is also named in the Introduction, which is not counted. |
| example_b | A short report: Covidence, Excel, coding by hand, Braun and Clarke. "We did not use GRADE-CERQual" is marked as negated, so CERQual is not counted. |
| example_c | A meta-ethnography: Noblit and Hare, second-order constructs, checking by a second reviewer, reflexivity. |
| example_d | The Methods heading has an unusual name ("Our way of working"), so the tool finds no Methods part and misses everything in it. The comparison shows these misses (false negatives). |

## Steps

Install the command with the `annotation` extra (see the main README), or
replace `methodtrace` with `python src/cli.py` when you run from the
repository. Work in an empty folder outside the repository; `EX` is the
path to this `examples` folder.

1. Run the tool on the papers:

       methodtrace batch thematic_synthesis EX/papers --out out

   `out/papers.csv` says that example_d has no Methods part.
   `out/paper_items.csv` has one row per paper and item, with the
   evidence sentences; `out/paper_item_table.csv` is the paper x item
   table (1 / 0).

2. Make a reference-standard workbook for the four papers:

       methodtrace workbook reference.xlsx example_a example_b example_c example_d --items items_ts

   With real papers, a person reads each paper and fills in this
   workbook. Here a script fills it with the made-up values:

       python EX/fill_workbook.py reference.xlsx

3. Compare the tool with the reference standard:

       methodtrace compare reference.xlsx out/hits/*.csv --papers out/papers.csv --out disagreements.csv --results results.csv

   `disagreements.csv` lists the cells where the tool and the reference
   differ, one row per item and mode: here only example_d, six rows,
   all FN (tool_analysis twice, lenient and strict, then stage_1,
   stage_1_term, stage_2 and stage_2_term).
   `results.csv` has the counts (TP, FP, FN, TN), recall and precision
   for each item and mode.
   Four papers are far too few for real numbers; the tool needs at least
   30 reference positives per item before it judges the item on its own.

4. Make the map (reporting rates, co-occurrence heat map):

       methodtrace map out/paper_item_table.csv --papers out/papers.csv --out map

   Without measured accuracy (`--accuracy`), `map/rates.csv` gives raw
   rates only, with the note "no accuracy given: raw rate only".

5. Read the results closely in a browser:

       methodtrace export out --html review.html

   `review.html` opens by double-click and shows, by paper or by item,
   the tool's judgement and the sentences behind it. It holds sentences
   from the papers (here made up).

On Windows, if the shell does not expand `out/hits/*.csv`, name the four
files (`out/hits/example_a.csv` and so on).

The test `tests/test_examples.py` runs these steps and checks the
results.
