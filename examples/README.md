# Examples

All papers here are **made up**: no study, author, funder or number is real, and no text is
copied from real papers.

## Four papers: what the tool finds and what it does not

    methodtrace batch transparency papers/ --out results/
    methodtrace export results/ --html review.html

`results/paper_item_table.csv` should have

| paper | `coi` | `fund` | `reg` | `data` | `code` | `reporting` |
|---|---|---|---|---|---|---|
| example_a | 1 | 1 | 1 | 1 | 1 | 1 |
| example_b | 1 | 0 | 0 | 0 | 0 | 0 |
| example_c | 1 | 1 | 0 | 0 | 0 | 0 |
| example_d | 1 | 0 | 0 | 1 | 0 | 0 |

and `review.html`, opened in a browser, shows the sentences behind each 1.

| paper | what it shows |
|---|---|
| example_a | Reports all six items in usual words. |
| example_b | "No external funding", "not registered" and data "on reasonable request" do not count. |
| example_c | **A miss.** "Every answer we were given can be read in Table S1." tells the reader where the data are, but no rule knows these words. The right value for `data` is 1. |
| example_d | **A false hit.** "The data are available in a public repository." does not say which one. The right value for `data` is 0. |

Mistakes like these are why rates over many papers are corrected with a sample that a person has judged.

## 600 papers: from a question to a rate

[docs/worked_example.md](../docs/worked_example.md) goes through a whole study, with papers made by
`make_papers.py` and a workbook filled in by `fill_workbook.py`.

## A profile of your own

[i2/](i2/README.md) has a small profile for the I² of meta-analyses, with five papers. It shows how a profile is written, and was never evaluated.
