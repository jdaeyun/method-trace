# MethodTrace

[![tests](https://github.com/jdaeyun/method-trace/actions/workflows/tests.yml/badge.svg)](https://github.com/jdaeyun/method-trace/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25194295.svg)](https://doi.org/10.5281/zenodo.25194295)

MethodTrace is a tool for meta-research on how research papers report
their practices and methods. It reads papers (PDF or JATS XML), searches
them with rules for wording that reports an item, shows the sentences it
found, and estimates from many papers how often each item is reported.
It is written for papers laid out as Introduction, Methods, Results and
Discussion, or close to it.

The design, the validation strategy and all final decisions are the
author's. The code was written with Claude Code; Antigravity was used as
an aid for code review.

> **Status (release 0.10.0): experimental. Accuracy on new papers has not
> been measured yet.** Check the result for a single paper against its
> evidence sentences; "no hit" does not mean "not reported". For rates
> over many papers, judge a random sample of them and use
> `map --reference`, which corrects the tool's error.
> The transparency profile (the default) was tuned on open access papers
> of 2023 from PubMed Central (mostly biomedical and life sciences); a
> blind sample of 2025 papers is being labelled. Changes: [CHANGELOG.md](https://github.com/jdaeyun/method-trace/blob/main/CHANGELOG.md).

## What it does

| | Command | What you get |
|---|---|---|
| **Read** | `parse` | The text of PDF and XML papers by part and section, with tables, as JSON or Markdown |
| **Find** | `run`, `batch` | For each paper and item 1 / 0, with the evidence sentences and their context; the default items are transparency statements (competing interests, funding, registration, data and code sharing, reporting guidelines) |
| **Look** | `export` | One HTML page to read the evidence in, beside the marked pages of your PDFs, and to note your own checks |
| **Estimate** | `annotate` or `workbook`, `agree`, `compare`, `map` | A random sample to judge, in the browser or in Excel, the agreement between the people who judge it, and from it corrected rates, differences between groups and co-occurrence, with intervals |

What is particular to it:

- **Only what is written on the page.** It looks for explicit traces of
  reporting, not for what the authors did or meant.
- **The tool's error is part of the result.** Rules make mistakes, and a
  raw rate counts them. Prediction-powered inference (PPI++) combines the
  tool's output on all papers with a person's judgement of a random
  sample of them, so a rate does not rest on the tool being accurate
  ([docs/statistics.md](https://github.com/jdaeyun/method-trace/blob/main/docs/statistics.md)).
  It corrects summaries over many papers, not the result of a single one.
- **Rules that can be read and changed.** They are patterns in YAML files.
  The same versions give the same output on every run.
- **Light.** An ordinary computer is enough, without a GPU or an API: about
  0.5 seconds per PDF (300 papers of 11 pages on average, one core of a
  2.1 GHz server). No text leaves the computer.
- **PDF reading measured against XML.** On 2000 research articles, drawn at
  random and read with release 0.10.0, 99% of the running text was found,
  96.3% of the words were in the same part as in the XML of the same
  paper, and 97% of the table cells had the same text, but only 85.9% also
  the same column heading and row label
  ([docs/pdf_vs_xml.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_vs_xml.md)).
  Use the XML when there is one.

## What it does not do

- **Judge quality or value.** Whether an item is reported says nothing
  about how good a study is.
- **Read closely in place of a person.** The evidence sentences are a
  starting point for reading.
- **Contain an LLM.** Rules miss unusual wording and do not understand
  context, where an LLM may do better; the two have not been compared.
  The answers of an LLM can be used with it (next section).
- **Contain OCR.** Scanned PDFs, and text in pictures (also a table given
  as a picture), are not read. Of a figure only the caption is read.
- **Read formulas.** The text of papers written in LaTeX, such as the PDFs of
  arXiv, is read like any other, but fractions, sums and other formulas come
  out as characters in a wrong order. From XML, formulas within a sentence are
  read as plain text ("I2 > 50"), and those on a line of their own are left out.
- **Read other files than PDF and JATS XML** (the XML of PubMed Central) as
  papers. LaTeX source (`.tex`), Word and HTML files, e-books and other XML
  (such as TEI) are not read, nor PDFs that need a password. Word, Excel and
  PowerPoint files are read only as supplements.
- **Read languages other than English.** The section names and the rules
  are English.

It is also not made for papers without the usual sections (essays,
commentaries, books): their parts are guessed badly.

## Use it with other tools

- **An LLM or another classifier, for items that rules find badly.**
  `methodtrace parse` cuts out the Methods or the tables; the other tool
  judges them; its answers go to `methodtrace map`, which corrects them with
  a judged random sample just as it does for the rules. Any CSV with
  `paper_id` and columns of 1 / 0, or of scores from 0 to 1, will do:
  [docs/parsed_papers.md](https://github.com/jdaeyun/method-trace/blob/main/docs/parsed_papers.md).
- **R.** `map --dsl` writes the input for regressions with the `dsl`
  package (design-based supervised learning).
- **Spreadsheets and your own programs.** All results are CSV files, the
  evidence is also there as JSON (`export --out`), and the reference
  standard is an Excel workbook or a CSV file.
- **OpenAlex and PubMed Central.** Scripts draw a random sample of papers
  and download them: [docs/corpus.md](https://github.com/jdaeyun/method-trace/blob/main/docs/corpus.md).

## Install

You need Python 3.9 or newer. With [pipx](https://pipx.pypa.io/),
MethodTrace gets its own environment and one command, `methodtrace`:

    pipx install methodtrace

or, to judge papers in an Excel workbook (`workbook`, and `compare`, `agree` or
`upgrade-workbook` with one, need openpyxl; the browser page of `annotate` does not):

    pipx install "methodtrace[annotation]"

`pip install methodtrace` (or `"methodtrace[annotation]"`) works the
same way in a virtual environment. From a copy of this repository,
`pipx install .` or `pipx install ".[annotation]"` installs the code as
it is on main. Running the scripts from the repository, and the tests:
[docs/architecture/development.md](https://github.com/jdaeyun/method-trace/blob/main/docs/architecture/development.md#run-from-the-repository).

## Quick start

1. Read papers (PDF or JATS XML) and look for the items of the default profile:

        methodtrace batch transparency papers/ --out results/

2. Draw a random sample of these papers, and fill in the workbook by hand
   without looking at the tool's results (steps 2 and 3 need the
   `annotation` extra; `methodtrace annotate judged.csv` with the same options is
   the same work in the browser, without it):

        methodtrace workbook judged.xlsx --from-batch results/ --sample 100

3. Turn the filled workbook into reference values. This also shows where the
   tool was wrong:

        methodtrace compare judged.xlsx results/hits/ --papers results/papers.csv --reference-table judged_reference.csv

4. Estimate how often each item is reported, corrected with the sample. The
   rates to report are in `map/rates_ppi.csv`:

        methodtrace map results/paper_item_table.csv --reference judged_reference.csv --out map/

5. Read the evidence sentences in a browser:

        methodtrace export results/ --html review.html

Without a judged sample, `map` gives raw rates, which count the tool's errors as
reporting: use them to explore only. To get just the text of the papers, for
another program:

    methodtrace parse papers/ --out parsed/ --parts methods,tables --format md

`methodtrace --help` lists all commands, `methodtrace COMMAND --help` the
options of one.

To see it all at work first, follow [a worked example](https://github.com/jdaeyun/method-trace/blob/main/docs/worked_example.md):
a small study from the question to the corrected rate, on made-up papers of which the truth is known. For a first
look, [examples/](https://github.com/jdaeyun/method-trace/blob/main/examples/README.md) has four short ones.

## Profiles

A profile holds the rules for a set of items. One comes with the tool:
`transparency`, for statements on competing interests, funding, registration, data, code and
reporting guidelines. Its [rule book](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_transparency.md)
has the definition of each item and the words it looks for. It is a draft until the blind sample is judged.

For other items, write [your own profile](https://github.com/jdaeyun/method-trace/blob/main/docs/profiles.md): a YAML file with the words to look for.

## Documentation

| To ... | Read |
|---|---|
| follow a small study from the question to the rate | [docs/worked_example.md](https://github.com/jdaeyun/method-trace/blob/main/docs/worked_example.md) |
| run the rules on papers, understand the output files, read the evidence in a browser | [docs/batch.md](https://github.com/jdaeyun/method-trace/blob/main/docs/batch.md) |
| get numbers out of tables and text | [docs/tables.md](https://github.com/jdaeyun/method-trace/blob/main/docs/tables.md) |
| judge a sample, and get rates, differences and co-occurrence | [docs/rates.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rates.md) |
| explain the judging to the people you ask | [docs/judging.md](https://github.com/jdaeyun/method-trace/blob/main/docs/judging.md) |
| check the statistics behind the rates | [docs/statistics.md](https://github.com/jdaeyun/method-trace/blob/main/docs/statistics.md), [docs/ppi_coverage.md](https://github.com/jdaeyun/method-trace/blob/main/docs/ppi_coverage.md) (simulations) |
| choose a profile, write your own rules | [docs/profiles.md](https://github.com/jdaeyun/method-trace/blob/main/docs/profiles.md) |
| write rules without regular expressions, with the help of an AI | [docs/rules_with_ai.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rules_with_ai.md) |
| give the text to an LLM or another program, and correct its answers | [docs/parsed_papers.md](https://github.com/jdaeyun/method-trace/blob/main/docs/parsed_papers.md) |
| use it from R | [docs/r.md](https://github.com/jdaeyun/method-trace/blob/main/docs/r.md) |
| know how PDFs are read, and change it | [docs/pdf_reading.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_reading.md) |
| see how well PDFs are read, and compare with GROBID, Docling and PyMuPDF4LLM | [docs/pdf_vs_xml.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_vs_xml.md), [docs/pdf_tools.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_tools.md); on arXiv papers: [docs/pdf_tools_arxiv.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_tools_arxiv.md) |
| read how the PDF reader was made: written by an AI, with no AI in it | [docs/pdf_parser_no_ai.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_parser_no_ai.md) |
| see how the tool is evaluated | [docs/evaluation.md](https://github.com/jdaeyun/method-trace/blob/main/docs/evaluation.md) |
| draw a random sample of papers and download them | [docs/corpus.md](https://github.com/jdaeyun/method-trace/blob/main/docs/corpus.md) |
| know what can change with a new version, and what stays | [docs/versions.md](https://github.com/jdaeyun/method-trace/blob/main/docs/versions.md) |
| run the code from the repository, change it or check a change | [docs/architecture](https://github.com/jdaeyun/method-trace/blob/main/docs/architecture/README.md), [development.md](https://github.com/jdaeyun/method-trace/blob/main/docs/architecture/development.md) |

## Questions, errors, changes

Found a wrong result, or have a question? Open an [issue](https://github.com/jdaeyun/method-trace/issues/new/choose): the
DOI of the paper and the place in it are enough. [CONTRIBUTING.md](https://github.com/jdaeyun/method-trace/blob/main/CONTRIBUTING.md) says how to report
without sending a paper, and how to change the code.

## How to cite

Cite the version you used. `CITATION.cff` has the citation data (GitHub
shows it as "Cite this repository"). Each GitHub release is archived on
Zenodo with its own DOI; the DOI
[10.5281/zenodo.25194295](https://doi.org/10.5281/zenodo.25194295)
stands for all versions and leads to the newest. To cite one version,
use the DOI of that version on its Zenodo page. Results depend on the tool version and on the
profile version: report both. They are in `papers.csv` of every batch (`tool_version`,
`profile_version`).

## License

MIT. The browser viewer comes with [PDF.js](https://mozilla.github.io/pdf.js/) (Mozilla, Apache License 2.0;
[viewer/pdfjs/LICENSE](https://github.com/jdaeyun/method-trace/blob/main/viewer/pdfjs/LICENSE)).
