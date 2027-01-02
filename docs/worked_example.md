# A worked example: from a question to a rate

This page goes through a small study from the question to the sentence in the
paper. The 600 papers are made up by a script, so the truth about each is known,
and at the end you can see how close the answer came. **The numbers say nothing
about real papers, nor how accurate the tool is on them:** how often an item is
reported, and how often the tool is wrong, were set in the script.

The commands take less than a minute. What a person does in a real study, judging
200 papers, is done here by a script.

## The question

> How often do papers tell the reader where their data are, and did this change
> between 2015 and 2025?

The item is `data` of the default profile, `transparency`. Its definition is in the
[rule book](rulebook_transparency.md): a place has to be named. "On reasonable request" does
not count.

## 1. Get the papers

    pipx install "methodtrace[annotation]"

Save [make_papers.py](../examples/make_papers.py) and
[fill_workbook.py](../examples/fill_workbook.py) in an empty folder (any Python from 3.9 will
do), open a terminal there, and make the papers:

    python make_papers.py example
    cd example

`papers/` has 300 papers of 2015 and 300 of 2025, as XML. In a real study this
is where you draw a random sample from a database ([corpus.md](corpus.md)).

## 2. Let the tool read all of them

    methodtrace batch transparency papers/ --out results/

`results/paper_item_table.csv` now has a 1 or a 0 for each paper and item. Counting the
ones gives the *raw rate* for `data`:

| | 2015 | 2025 | Difference |
|---|---|---|---|
| Raw rate | 23.0% | 46.7% | 23.7 points |

It is tempting to stop here. But a raw rate counts what the tool *found*, and the tool makes two
kinds of mistakes:

- It **misses** unusual wording: "Every answer we were given can be read in Table S1."
- It **counts** what only sounds right: "The data are available in a public repository."
  Which one?

## 3. Judge a random sample yourself

Draw 100 papers of each year at random:

    methodtrace workbook judged.xlsx --from-batch results/ --sample 100 --strata year

Now a person reads these 200 papers and fills in the workbook, without looking at
what the tool found. In a real study this is most of the work
([how to judge](judging.md)). Here a script fills in the truth:

    pipx run ../fill_workbook.py judged.xlsx truth.csv

(`pipx run` gets the package that the script needs, openpyxl. With a pipx before 1.4.2, use `python` of an environment that has it.)

## 4. Compare

    methodtrace compare judged.xlsx results/hits/ \
        --papers results/papers.csv --reference-table judged_reference.csv

It prints how often the tool was right on the judged papers. For `data`:

| | The person: yes | The person: no |
|---|---|---|
| **The tool: 1** | 60 | 14 |
| **The tool: 0** | 17 | 109 |

So the tool was wrong on 31 of 200 papers. That need not be a problem for a rate, as long as the
mistakes are taken into account. That is the next step.

## 5. Correct the rates

    methodtrace map results/paper_item_table.csv --out map/ \
        --reference judged_reference.csv \
        --papers results/papers.csv --strata year --by year

The rates are in `map/rates_ppi.csv`, and the difference between the years is in
`map/differences_ppi.csv`. They combine the tool's answers on all 600 papers with the
person's on 200 (prediction-powered inference, PPI++; [which estimate to
report](rates.md#which-estimate-to-report)). `map/rates_ppi_by_year.svg` shows
all six items:

![Six small charts, one for each item, with the rate in 2015 and in 2025. Each has a blue dot with its interval (PPI++) and a hollow dot with a mostly longer interval (judged papers alone).](worked_example/rates_by_year.png)

## 6. Look at the truth

With real papers this step does not exist. Here `truth.csv` has the answer for
all 600:

| `data` | 2015 | 2025 | Difference, in points |
|---|---|---|---|
| Raw rate | 23.0% | 46.7% | 23.7 |
| Corrected (95% interval) | 20.0% (12.7 to 27.3) | 54.2% (45.5 to 63.0) | 34.2 (22.8 to 45.6) |
| Truth | 21.7% | 54.0% | 32.3 |

- **The raw rates made the change look smaller than it was**: 23.7 points instead of
  32.3. In 2015 the false hits outnumbered the misses; in 2025, when more papers had something to miss,
  it was the other way round.
- **The correction came close, and says how sure it is.** The truth is in all three
  intervals. That is not certain: of many such intervals, about 5 in 100 miss it. The seeds were not
  chosen to make this example look good.
- **The gain over the 200 judged papers alone is small for this item**: as if about 1.1 to 1.2 times as many
  had been judged (the column `gain`). The tool disagrees with the person too often to give
  more. It is larger for items the tool finds well.

## 7. Write it up

> We read 600 papers, 300 from each of 2015 and 2025, with MethodTrace (version, profile
> version). One person judged a random sample of 100 papers from each year without seeing the tool's results.
> Rates were estimated from both with prediction-powered inference (PPI++).
> The share of papers that say where their data are rose from 20.0% (95% CI 12.7
> to 27.3) to 54.2% (45.5 to 63.0), a difference of 34.2 percentage points (22.8 to 45.6).

Add how the papers were found, and report the versions, which are in `results/batch_run.json`.
`map/paper_flow.csv` has the number of papers at each step.

To see the sentences behind the numbers, open `review.html` after

    methodtrace export results/ --html review.html

## With your own papers

- Put your PDF or XML files in a folder and start at step 2. The year of an XML file is
  read from it. For PDFs, give a CSV with `paper_id` and `year` to `workbook` and `map` with `--papers`.
- Judge in the browser instead of Excel: `annotate` ([rates.md](rates.md#in-the-browser-beside-the-paper)).
- Have some papers judged by two people, and report [how far they agree](rates.md#two-or-more-people-agree).
  The correction is only as good as the judgements.
- If the papers come from a few journals, read about [the broader
  literature](rates.md#the-broader-literature---cluster) first.

On Windows, write each command on one line, without the `\`.
