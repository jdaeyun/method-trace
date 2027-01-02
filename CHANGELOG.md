# Changelog

All notable changes to MethodTrace are listed here. Version numbers
follow [Semantic Versioning](https://semver.org/): while the version
starts with 0, rules and output columns may still change between
versions.

## Unreleased

- The package has one profile, `transparency` (January 2027). `thematic_synthesis`, `cerqual` and
  `target_trial_emulation`, drafts on hold that were never evaluated on new papers, are no longer in it, nor their rule books in docs/:
  - `methodtrace batch cerqual ...` and `--items items_ts`, `items_cerqual` or `items_tte` no longer work by name. Use release 0.10.0, or
    the YAML files, which are now in [tests/profiles/](tests/profiles/README.md) for the tests.
  - Removed: the scripts that screened papers for thematic synthesis (`corpus/make_screening.py`, `make_fulltext_screening.py`,
    `make_split.py`, `screening.yaml`).
  - Writing your own profile works as before, and is described in [docs/profiles.md](docs/profiles.md).
- The items file that a profile names (`items:`) is looked for beside the profile first (January 2027). Before, it had to be in the folder the
  command was run from.
- PDFs (January 2027):
  - Corrected: in some PDFs (many of BMJ journals) the size of a heading hung on the letters of its word, so "Discussion" was taken for a smaller
    heading than "Methods" and its text stayed in the Results.
  - Corrected: in some PDFs made with LaTeX a prime was read as a zero ("600" or "60^0" for "60′").
- New page [docs/worked_example.md](docs/worked_example.md) (January 2027): a small study from the question to the corrected rate, on 600 papers made up by
  `examples/make_papers.py`, of which the truth is known.
- The four papers in `examples/` are now for the default profile. The ones for thematic synthesis are in `tests/ts_example/`.
- New page [docs/versions.md](docs/versions.md) (January 2027): what a new version may change, and the names of commands, files and columns that
  stay as they are until the next middle number.
- New: [CONTRIBUTING.md](CONTRIBUTING.md), with how to report a wrong result without sending a paper, and forms for issues and pull requests (January 2027).
- Profiles (January 2027): a long pattern can be written as a list of its alternatives, one on a line with a comment, and a piece that
  several patterns share is written once, under `shared_patterns`, and named as `{{name}}`. See "Long patterns" in
  [docs/profiles.md](docs/profiles.md). The transparency profile is written in this way now. Its rules are the same.
- New command `methodtrace check my_profile.yaml` (January 2027): tries examples on the rules, for people who do not read regular expressions. An item of an
  items file can have `examples`, sentences that must count and sentences that must not, and the quoted examples in the comments of a profile are
  tried on the pattern below them. The rule book shows the examples of the items.
- The items of the transparency profile have examples (January 2027), made-up sentences that count and that do not. They stand in the
  [rule book](docs/rulebook_transparency.md), and `methodtrace check transparency` tries them on the rules.
- pypdf is held below version 8 (January 2027): an error inside it leaves signs out without a message, so a new major version is tried first.
  `requirements-lock.txt` has the versions of the published measurements of 0.10.0 again.
- `methodtrace compare judged.xlsx results/hits/` takes the folder in place of its files (January 2027). `results/hits/*.csv` works as before, where the
  shell expands it; on Windows a long list of files is too long a command.
- `batch_run.json` has the versions of the profile and the items file too (January 2027).
- Profiles (January 2027), corrected:
  - the rule book left out the comments in a list that stands as far left as its key, as many programs write YAML;
  - an empty list as a pattern (`unless: []`) is refused, and not read as no condition;
  - `items: my_items` finds `my_items.yaml` beside the profile.
- New page [docs/rules_with_ai.md](docs/rules_with_ai.md) (January 2027): instructions to give to an AI that writes the rules of a profile, and how to check
  what it wrote. MethodTrace itself still contains no AI.
- New page [docs/r.md](docs/r.md) (January 2027): MethodTrace from R, with the sentences, table cells and items as data frames.
- New example [examples/i2/](examples/i2/README.md) (January 2027): how to write a profile of your own, with the I² of made-up meta-analyses. It is not in the package
  and was never evaluated.
- Transparency profile, data shared (January 2027). These no longer count:
  - data that will not be public, in more wordings;
  - a request in other words ("through the corresponding author", "available to request");
  - access after an approval or an application, when no deposit is named;
  - the data of others: "in the cited publications", "publicly accessible datasets", and some large public databases by name, such as
    UK Biobank, TCGA and NHANES;
  - in a data availability statement, a sentence on code alone;
  - a registration, a protocol or a checklist, also one with the DOI of a repository.
  - data promised for later ("will be made available after publication"), when the deposit is not named. With its name
    ("will be deposited in Dryad") they count;
  - in a data availability statement, data said to be "publicly available" with no place named. The question is
    now whether the paper tells the reader where the data are. "The data supporting this article are available" names none. "In a public repository" still counts without the name, which often stands in another sentence.

  Data said to be at GitHub or GitLab count anywhere in the paper.
- Transparency profile, the other items (January 2027), each change tried on its own:
  - funding: a university that the XML metadata name only as the payer of the open-access fee no longer counts
    (the fee alone never did, and the item's description for people who judge now says so), so XML and PDF agree better. Nor do words of funding in the results (the funders of
    included studies, a family's "financial support"), or "with the support of" a program or a helper.
    "Funded in whole, or in part, by" counts. So does a study paid for by its authors ("self-funded"), also beside "no external funding"
    in one sentence, but not "was not self-funded":
    the question is now whether the paper says who paid for the study;
  - registration: "registered to PROSPERO", "which was registered via ClinicalTrials.gov", "we registered this review in PROSPERO" and a number beside "PROSPERO" count.
    A trial number in the discussion (a trial of others), "pre-registration programme" (education), and scans or people
    that "were registered" do not;
  - reporting guideline: "PRISMA diagram" and "CONSORT diagram" count like "flow diagram". The CRUI-CARE agreement, a "CARE model"
    and the PROCESS macro do not;
  - code: diagnosis codes (ICD) and the code tree of interviews do not count.

## 0.10.0 - 2027-01-02

A release for the reading of PDFs and tables, and for rates with `--cluster`, `--eligible` and `--numbers`. What to change in your own work:

- **If you use tables, parts or sections of PDFs**, read the papers again, and do not mix output of this release with output of 0.9.2.
  Abstracts, running headers, headings and tables over several pages are read differently.
- **If you made rates with `map --cluster`**, run `map` again: they change a little in random samples. They can change much when the
  tool found far more in the papers that were not judged.
- **If you made rates or means with `map --eligible` or `map --numbers`**, run `map` again too. For very rare and nearly universal items, and for numbers
  that lie close together, earlier results could be wrong.
- **If a script runs `compare` on final answers**: it now stops when some are not settled and a file is to be made from them. Settle them, or
  add `--allow-unsettled` to go on without them, as before.
- **If a script runs `map --eligible` with a reference without any item**: it is refused now.
- New: `phrase --profile NAME --try SENTENCE`, `parse --out PAPERS.jsonl`, `map --cluster` together with `--eligible` and `--numbers`, and a warning
  when the judged papers look drawn by a `--by` column and `--strata` is missing.
- The rules of the bundled profiles are the same. An item can still come out differently where the text of a PDF is read differently.

How this release reads PDFs, against the XML of the same papers and against earlier releases, is in
[docs/pdf_vs_xml.md](docs/pdf_vs_xml.md), and next to other tools in [docs/pdf_tools.md](docs/pdf_tools.md). Accuracy of the judgements on
new papers has not been measured yet.

All changes:

- Docs: [docs/pdf_vs_xml.md](docs/pdf_vs_xml.md) and [docs/pdf_tools.md](docs/pdf_tools.md) have the results of this release, measured
  on the same papers as before (January 2027).
- Docs: [docs/statistics.md](docs/statistics.md) gives the reasons for choices that it had only stated (January 2027): why the estimate of
  PPI++ is not moved, why the term for pairs of items does not follow the estimated rates, how the term for clusters belongs
  together with the warning for rare values, and why some simulated settings are not counted. New there: the bootstrap, tried and left
  out. This did not change a formula.
- Corrected: with `--eligible` and `--numbers`, the weight of the tool (`lambda`) could be far above 1 when the tool found no number in
  some papers, or a filter left papers out. This happened for very rare and nearly universal items, where it was small, and for
  numbers that the tool had all near their mean: there the interval could be missing or far too wide, and the mean far off. The weight
  is now at most 1 in these cases. Other results stay the same (January 2027; docs/statistics.md, `ppi_among`).
- Changed: for the difference of two groups with `--cluster`, each group has its own factor G / (G - 1). With the same clusters in both
  groups nothing changes; when no cluster is in both, the interval is wider, by at most 5% (January 2027).
- Corrected: in `screening.csv`, the lower end of `found` is exactly 0 when no judged paper among those kept is eligible. It was
  a little above, which the three decimals of the file did not show (January 2027).
- Docs: [docs/statistics.md](docs/statistics.md) and [docs/rates.md](docs/rates.md) said wrongly when `screening.csv` has no values with
  `--strata`: it is when the papers kept, or those left out, are in more than one stratum. Also more exact: which judged papers
  count with `--eligible`, and the interval of the judged numbers alone with `--strata` (January 2027).
- Tables of PDFs (January 2027):
  - New: in a table over several pages, the first rows of a page stand under the names of the page before: `row_group` ("Lamps" over
    "Red" on one page and "Blue" on the next) and, for rows without a label of their own, `row_label`. They had none. The same over three and more pages, and for a second
    level of names.
  - Corrected: a table in one column of a page with two columns was missed or mixed with the other column when
    it has no caption that the reader knows, as in many papers that are not in English. Lines beside the rules of a table are not its
    rows now, and two tables side by side are two.
  - Corrected: "Table 1a" and "Table 1b", "Table 1" and "eTable 1", "Table 1.1" and "Table 1.2", and two tables with the same number and
    different titles were taken for parts of one table, so the second one could get the headings of the first.
  - Corrected: a column with few texts after a column with few texts was lost, and its texts went to the next column.
  - Corrected: a caption that a page has at two places ("Table 1 (Continued)" in both columns) gave one table, not two. A copy of a
    table, as in PDFs that hold the page of the manuscript unseen under the printed one, still counts once.
  - Corrected: in tagged PDFs, a short heading over two columns could stand over one, an empty heading cell could push the next
    heading one column to the right, a cell over an empty row was one row too high, and a tagged cell could claim rows that the table does
    not have. The cells come in the order of their places, so the viewer does not show one such table as two.
  - Corrected: text in small print between two rules, such as the funding and the interests of the authors on the last page,
    could be taken for a table without a caption. Its items were then not found.
  - Smaller ones: a raised letter kept when its cell is cut in two, a row of headings under a bare "Table 2" that became the title, and
    the letter of a note under a table of two lines.
- Reading of PDFs (January 2027):
  - Changed: an abstract that a file has after the text of the two columns under it, as many journals do on the first page, is read
    before them. The sentences of the introduction were in the wrong part, or the abstract in the middle of them.
  - Changed: running headers and footers are found by their place on the page too. Those that a file has in the middle of the text
    stayed in it before, and so did small licence lines under a header as large as the text.
  - Changed: the letters of headings count also in papers whose sections are not named Introduction, Methods and so on, when the
    numbers of the headings or the bookmarks of the PDF show which lines they are. Fewer lines in the letters of the text are taken for headings.
  - Corrected: the words before a formula on a line of its own ("We can write") were taken for a heading.
  - Corrected: a DOI that is broken at a hyphen at the end of a line lost what comes after it.
  - Corrected: `reading_image_pages` counts a scanned page also when its picture is in a form (a page within the page), and not a
    small logo in one.
  - Corrected: the viewer marks sentences also in fonts that do not say their letters, and with mathematical letters. A word right beside
    such a letter does not count as a whole word.
  - Corrected: words with the hyphen U+2010, or with a soft hyphen in them, count when a word broken at a line end is joined.
  - Corrected: after two captions side by side, rows of a table further down the page were cut in two at the same place.
  - Corrected: a link to a reference after a word with joined letters ("fi") was not found in its sentence.
  - Corrected: signs of fonts that only a form of the page names are read.
  - Corrected: a text after the word "Abstract" that is too long for an abstract is left as it was; before, it lost the word.
  - Smaller ones: `reading_order` keeps the first heading of a right column that starts a little higher in its column; "10^+5" is not marked
    twice; joined letters that the reader knows do not count as garbled.
- New: `parse` marks headings that stand at the start of a line of text ("Theorem 2. Let ...", "Interviews. Two authors ..."):
  `run_in` in the JSON, `###` in Markdown, where the other headings have `##` (January 2027).
- Corrected: in XML papers, a section on supplementary files inside the Introduction made the rest of the Introduction, and sections after it
  whose names say nothing, back matter (January 2027).
- Corrected: `values.csv` had a row without a number for a power too large for one ("10^500"). There is no such row now (January 2027).
- Corrected: `annotate --folder` finds the papers by their ids when the file names none, as after `agree --final` for two workbooks
  (January 2027).
- Corrected: the page for judging stopped with an error when "Only outside the Methods" was taken away after the answer had changed; and
  the page as one file finds a renamed paper also when it was made without the papers (January 2027).
- `map --numbers`: a column where no paper gives a number is in `means.csv`, with 0. Before, it was left out without a word (January 2027).
- `map --eligible`: a reference without any item is refused. Before, `rates_ppi.csv` was empty. With a filter, `screening.csv` is still
  made from it (January 2027).
- Corrected: supplementary workbooks in Japanese had the reading of each word in kana after it, and a .docx or .pptx whose parts are
  named in capitals was empty (January 2027).
- New: `map --cluster` goes with `--eligible` and with `--numbers`: the rate among the eligible papers, and the mean of a number, for the
  broader literature. The `cluster_` columns of `means_ppi.csv` and `mean_differences_ppi.csv` are new (January 2027).
- New: `means_ppi.csv` has the share of the papers that give the number (`share_with_number`) also by PPI++, with its interval (January 2027).
- New: `map` warns when the judged papers look drawn by a `--by` column and `--strata` is missing. Groups with few papers are put
  together for this, and papers that the tool could not read are not counted (January 2027).
- Changed: with `--cluster`, the weight of the tool (`cluster_lambda`) is computed with the rate of the judged papers, not with the corrected
  rate. When the tool found far more in the papers not judged, the weight grew by itself: a little for
  rates, without limit for scores and numbers that lie close together. In random samples the results hardly change
  (January 2027; docs/statistics.md, Cluster-Robust PPI++, "Rate for the weight").
- `means_ppi.csv` and `mean_differences_ppi.csv`: when only the `cluster_` interval is missing, the note says why; and `strata` is filled in also when there are
  too few numbers for a mean (January 2027).
- Changed: `compare` stops before it writes `--reference-table`, `--reference-numbers`, `--results`, `--pair-errors` or `--group-results` from
  a file of final answers in which some are not settled. `--allow-unsettled` writes them without these answers, as before. The
  word "discussion" in `settled_by` may have capitals and spaces around it (January 2027).
- New: `phrase --profile NAME --try SENTENCE` shows which entries of a profile find a sentence, and why an entry
  whose words are there gives no hit, or which word negates it (January 2027).
- New: `parse --out PAPERS.jsonl` writes all papers to one file, one on each line (January 2027).
- The page for judging marks the button for the CSV when 20 answers are in no CSV, and when all papers are done, also in a browser that keeps
  no answers. Answers taken from a CSV are not counted as new (January 2027).
- Corrected: "Figures 3 and A1-3" lost Figure 3 (`include_cited_floats`; January 2027).

## 0.9.2 - 2027-01-01

A release for the reading of PDFs and tables. What to change in your own work:

- **If you use numbers from tables** (`tables.csv`, `values.csv`, `map --numbers`), read the papers again. Before, a 4 with
  the raised footnote 1 was "41"; it is now "4^1" in `tables.csv`, and `values.csv` takes the 4.
- **If you looked up papers with `corpus/add_details.py`** and OpenAlex refused one, your key may stand in the error message. If others
  can read that log, get a new key.
- Papers set as on arXiv are read better: tables over their captions, appendices, numbered headings.
- The rules of the bundled profiles are the same.

How this release reads PDFs of medical papers is in [docs/pdf_vs_xml.md](docs/pdf_vs_xml.md) (nearly as 0.9.1 does), and how it reads papers
from arXiv in [docs/pdf_tools_arxiv.md](docs/pdf_tools_arxiv.md). Accuracy of the judgements on new papers has
not been measured yet.

All changes:

- Docs: MethodTrace, GROBID, Docling and PyMuPDF4LLM compared on 100 papers from arXiv and on single tables
  (docs/pdf_tools_arxiv.md; January 2027), with the scripts to repeat it in evaluation/arxiv/.
- Docs: [pdf_vs_xml.md](docs/pdf_vs_xml.md) and [pdf_tools.md](docs/pdf_tools.md) have the results of this release, and
  [the article on the PDF reader](docs/pdf_parser_no_ai.md) those on arXiv papers (January 2027).
- Corrected: in the cells of tables, a raised number after a number (a footnote or a citation) was read as more digits of
  it: a 4 with footnote 1 was "41". It is now "4^1", for PDF and XML, in `tables.csv` and `methodtrace parse`, and
  `values.csv` takes the 4 (January 2027).
- Corrected: `values.csv` took the number of a footnote for the value when several stood before it ("I2^1,2 = 47%" was 2),
  and for the end of a range when a range of them stood after it ("12^1-2" was 12 to 2). The `raw` column no longer ends
  in a space after a range (January 2027).
- Corrected: when OpenAlex refused a single paper, `corpus/add_details.py` showed the address with your `OPENALEX_API_KEY`
  and `OPENALEX_MAILTO` in its error message. If such a message is in a log that others can read, get a new key (January 2027).
- PDF: papers set as on arXiv are read better (January 2027):
  - a table whose caption stands below it, in letters of the size of the running text, is found by its rules, also on a page
    turned sideways;
  - a column of whole numbers alone in their lines (the labels of the rows) is no longer taken for page numbers in a table that
    stands above its caption;
  - appendices after the reference list ("A Proofs", "Appendix C: ...") are back matter with their headings, not entries of the
    list;
  - subheadings with a letter for a number ("a Sampling", "b Counts") are headings;
  - a numbered subheading in a font of its own ends where the running text starts on its line ("2.1.3 Choice of the halls We
    visited ...");
  - numbered headings are found in a paper in which none has a common name ("1 Rooms", "2 Doors"), and the running header of a
    section with its page number is not one.

## 0.9.1 - 2027-01-01

A release of corrections. If you used one of these options with an earlier version, run `map` again:

- `--strata`: the 95% intervals were too narrow when the strata have different rates.
- `--eligible`: the 95% intervals were too narrow with many "unclear" judgements.
- `--numbers` (new in 0.9.0): one badly misread number made the interval far too wide.

Rates without these options are as in 0.9.0, and so are the rules of the bundled profiles and the reading of text and tables. So the
results in [docs/pdf_vs_xml.md](docs/pdf_vs_xml.md) hold for this release too. Accuracy of the judgements on new papers
has not been measured yet.

All changes:

- Corrected: with `--strata`, the 95% intervals were too narrow when the strata have different rates or means. The strata's
  shares of the papers were taken as known, though another sample of papers would have others. The intervals of the rates, their
  differences, co-occurrence, `--eligible` and `--numbers` now have this part of the variance too. The estimates are the same.
  Where the strata are alike nothing changes much; the more they differ, the wider the intervals become. Results
  without `--strata`, and the `cluster_` columns, are as before ([docs/statistics.md](docs/statistics.md); December 2026).
- Corrected: with `--eligible`, the 95% intervals of the PPI++ rates were too narrow when some eligible papers were
  judged "unclear" for the item and other judged papers were not eligible. The more "unclear", the larger the error; with
  none, nothing changes. The rates change little (only by the weight of the tool's values) (December 2026).
- Corrected: `--numbers`: one number that the tool misread by far, on any paper, made the interval of the PPI++ mean very
  wide. The size of a typical error is now taken from the judged numbers. With `--strata` the interval was also too wide
  when the strata have different means and were not judged in proportion to their size. When all numbers are equal
  there is no interval, in place of one without a width. The means are the same (December 2026).
- [docs/statistics.md](docs/statistics.md) names earlier work on the small-sample term: "double sampling" with a fallible
  classification, and exact intervals for it; the same for strata, clusters, co-occurrence and group differences, with the limits of the term there.
  It also says how PPI++ relates to the regression estimate of survey sampling (December 2026).
- [docs/rates.md](docs/rates.md) shows how to fit a regression in R from `dsl_input.csv` (`--dsl`), with which columns, also
  with "unclear" judgements and with two items in one regression. Tried with the `dsl` package (December 2026).
- `methodtrace rulebook`: an item with `kind: number` says which number the tool takes out, and the item on eligibility
  that a person decides. Both said that the tool does not look for the item yet (December 2026).
- New page [docs/pdf_parser_no_ai.md](docs/pdf_parser_no_ai.md): an article on how the PDF reader was made, what it is
  built from and how it compares with other tools (December 2026).
- Web site: pages can have pictures, and a link to a page shows its title, first paragraph and picture on sites that
  read Open Graph tags (December 2026).

## 0.9.0 - 2026-12-31

The largest changes since 0.8.0, with what to change in your own work:

- Numbers can be compared between papers, such as the I2 they report: one number per paper, its mean by PPI++ with a judged
  sample, and people can judge numbers in the browser page and the workbook.
- `papers.csv` has the title, DOI, year and journal of XML papers, so rates by year need no file of your own. Papers that are
  there twice are named.
- `map` draws the rates with their intervals, and writes how many papers there are at each step and with what it was run.
- `papers.csv` and `values.csv` have new columns, after the ones they had.
- In `values.csv` the P value in "I2 (p = 0.02)" is no longer taken for the I2. Read the papers of one study with one version.
- The rules of the bundled profiles, the reading of text and tables, and the corrected rates are as in 0.8.0. So the results in
  [docs/pdf_vs_xml.md](docs/pdf_vs_xml.md) hold for this release too. Accuracy of the judgements on new papers has not been
  measured yet.

All changes:

- `papers.csv` of `batch` and `parse` has the paper's `title`, `doi`, `year` and `journal`, and the JSON of `parse` has them as
  `about`. From XML all four are taken from the article's metadata; from a PDF only the DOI, when it is clear. So
  `map --papers results/papers.csv --by year` works for XML papers without a file of your own.
- A paper that is there twice, as the same file or with the same DOI, is named by `batch`, `parse`, `workbook`, `annotate` and `map`, and in
  the new column `same_as` of `papers.csv`. It is not left out: remove one of the two files.
  See [docs/batch.md](docs/batch.md#title-doi-year-and-papers-that-are-there-twice).
- One number per paper: an entry of a profile's `values` can say with `per_paper` which of its values stands for the paper (the
  first in the abstract, else in the results; the median ...). `batch` writes it to `paper_values.csv`, and the new last column
  `used` of `values.csv` marks the values it is from.
  See [docs/tables.md](docs/tables.md#one-number-per-paper-paper_valuescsv).
- `map --numbers` compares such numbers: their mean among the papers that give one, and its difference between groups, by PPI++
  from the tool and a judged random sample. See [docs/rates.md](docs/rates.md#means-of-numbers---numbers).
- `values.csv`: the P value in "I2 (p = 0.02)" is no longer taken for the I2 (`p_values: true` in the entry takes it, for a name
  such as "significant"), and "between 60% and 85%" is a range.
- People can judge numbers in the browser page and in the workbook: an item with `kind: number` in the items file asks for one.
  `agree` says how often two people gave the same number, `compare --values` how often the tool did, and
  `compare --reference-numbers` writes the reference for `map --numbers`. See [docs/rates.md](docs/rates.md#judge-numbers).
- `map --reference` draws the rates with their intervals (`rates_ppi.svg`), and with `--by` the groups side by side and
  the differences. See [docs/rates.md](docs/rates.md#figures). The numbers at an axis have as many digits as they need to differ.
- `map --numbers --reference` lists the judged papers in which the tool and the person differ (`number_errors.csv`).
- `map` writes `paper_flow.csv` (how many papers there are at each step) and `map_run.json` (options, versions, SHA-256 of the
  input files, messages); `batch` writes `batch_run.json`. See [docs/rates.md](docs/rates.md#what-to-report-about-the-run).
- `corpus/add_details.py` looks up the year, journal, ISSN and publisher of papers by their DOI in OpenAlex, for PDFs.
  See [docs/corpus.md](docs/corpus.md#look-up-the-year-and-journal-of-pdfs).
- `workbook` and `upgrade-workbook` take an items file without a `version`, as `annotate` does.
- An input file that is not there is named in one line, without a Python traceback.
- For Python programs, `methodtrace` also has `ppi_among`, `ppi_pair`, `ppi_number` and `ppi_number_difference`.

## 0.8.0 - 2026-12-31

The largest changes since 0.7.0, with what to change in your own work:

- Powers of ten are written with "^": "5 × 10^5", not "5 × 105". So the text of sentences, `tables.csv` and `values.csv`
  can differ from 0.7.0. Read the papers of one study with one version.
- `tables.csv` and `values.csv` have a new column, `table_level`, after `table_check`: which tables to compare with the
  PDF first. The JSON of `export` has it as `level` and has `schema_version` 5. Scripts that read these need a look.
- The increment sign and the micro sign are the Greek letters Δ and μ, in the text of PDF and XML papers and in the tables.
- `methodtrace parse` says where formulas stand in a PDF, marks raised and lowered letters (`marked`), gives the `level` of
  each table, and can write to standard output (`--out -`).
- MethodTrace can be used from Python: `import methodtrace`.
- There is a page for the people who judge papers: [docs/judging.md](docs/judging.md).
- The rules of the bundled profiles are the same.

How this release reads PDFs next to 0.7.0 is in
[docs/pdf_vs_xml.md](docs/pdf_vs_xml.md). Accuracy of the judgements on new
papers has not been measured yet.

All changes:

- Tables of PDFs:
  - A heading over two lines that lie in two header rows ("Crude OR" over "(95% CI)") stands over its
    own columns only. Before, its first line could stand over the next columns too.
  - Row labels of several lines in the middle of the rows between two rules are one cell, for all of
    these rows.
  - Tagged PDFs: the headings printed again on the next page, which often have no tag, are read from
    the page. Before, the first row of values there could be taken for the headings. When the tags
    leave out cells, the table is rebuilt from the positions of its letters.
  - A row with only values in brackets ("(3.9%)", "(1.2-3.4)") under the numbers of the row above is part
    of that row, when its label goes on from there ("Death" over "before 30 days, n (%)").
  - Two parts of a table side by side in the columns of a page are two parts also when their captions
    ("Table 1 ..." and "Table 1 (Continued)") stand on one line.
  - `table_check` has two more signs: a table with one row whose rules go on further down the page, or
    with rules after each row below it; and two texts in one place of the grid.
  - tables.csv and values.csv have a new column, `table_level`: `clear` for a table with a plain layout,
    `doubtful` for one with a `table_check`, `ordinary` for the rest. It helps to decide which tables to
    compare with the PDF first ([tables.md](docs/tables.md#table-cells-tablescsv)).
- Text of PDFs:
  - The authors' addresses in small print on page 1 are no longer part of the introduction (`part` is
    `unknown`), and a sentence that they interrupt is whole.
  - "Author information", "Corresponding author" and "Notes" start the back matter in the second half
    of a paper.
  - Numbered entries of a reference list without a heading are not taken for section headings.
  - Labels and numbers inside a flow chart are not taken for the text of a text box.
  - A letter and its accent are one character (Unicode NFC), in PDF and XML text. The increment sign (U+2206)
    and the micro sign (U+00B5) are the Greek letters Δ and μ.
- Powers of ten are written with "^", in the text and the tables of PDF and XML papers: "5 × 10^5" and
  "1.2 × 10^-7". Before, the raised exponent was plain digits ("5 × 105"), and a few exponents in PDFs were lost.
  In values.csv the power is part of the number ("1.2 × 10^-5" is 0.000012, "10^3-4" is from 1000 to 10000, but
  "10^3-1" is 1000). Other raised and lowered text stays as it was.
- `methodtrace parse`: the JSON of a PDF lists where formulas on lines of their own stand (`equations`: page, box,
  number, the sentence before, the sentences that name it), for a person or a program that looks at the page. What a formula
  says is still not read ([parsed_papers.md](docs/parsed_papers.md#where-formulas-stand)). `--parts` knows `equations`.
- `methodtrace parse`: in the JSON a sentence with raised or lowered letters has a second form with marks, `marked`:
  "CO_2", "w_{ij}", "R^2", and "^{12}" for a raised citation, in PDF and XML papers. `text` stays as it was
  ([parsed_papers.md](docs/parsed_papers.md#raised-and-lowered-letters)).
- `methodtrace parse`: the tables of a PDF have `level` (the `table_level` of tables.csv), to choose which tables to show to a
  person or to a model that reads pictures ([parsed_papers.md](docs/parsed_papers.md#which-tables-to-look-at)). `--marked`
  writes the Markdown with "R^2" and "CO_2". `--out -` writes one paper to standard output.
- MethodTrace can be used from Python: `import methodtrace`, then `methodtrace.parse_paper("paper.pdf")`, `markdown`, and
  the functions of the corrected rates ([parsed_papers.md](docs/parsed_papers.md#from-python)).
- The viewer shows the level of each table and can list one level at a time, the doubtful ones first; the exported checks
  have it too. The JSON of `export` has `level` on a table and `schema_version` 5.
- A raised number that stands on its own after a lowered or italic letter ("I" and "2" of "I2 = 0%") is no longer taken for a
  page number and left out of the text of a PDF.
- A raised citation after a closing quotation mark or a percent sign ends a sentence too: "... in the dark.’14 Some ...",
  "... was 77%.3 Some ...".
- "Eq.", "Eqs." and "Eqn." do not end a sentence, in PDF and XML text: "given in Eq. (5)" is one sentence.
- [docs/judging.md](docs/judging.md): a page for the people who judge papers, without Python and without knowing
  MethodTrace. The page of `annotate` links to it.
- [docs/ppi_coverage.md](docs/ppi_coverage.md) has the results of this release; its tables were made with 0.2.1 before. The coverage
  of the PPI++ intervals is as it was, and those from PDFs are a little narrower.

## 0.7.0 - 2026-12-30

The largest changes since 0.6.0, with what to change in your own work:

- Papers can be judged in the browser, with the paper beside the items
  (`methodtrace annotate`), also by people without Python. The Excel workbook
  stays.
- `methodtrace agree` gives the agreement between two or more people who judged
  the same papers, and collects their final answers.
- `methodtrace map --eligible` gives rates among the eligible papers only, and
  corrects for the errors of the filter that chose them. `rates_ppi.csv` has two
  more columns.
- The viewer shows the evidence, and the tables as they were read, beside the
  marked pages of your own PDFs. `tables.csv` has four more columns at the end,
  and the JSON of `export` has `schema_version` 4 (`file` is the name without
  the folder). Scripts that read these need a look.
- PDF tables full of text keep their rows better, so the rows of `tables.csv`
  can differ from 0.6.0. Read the papers of one study with one version.
- The project has a web site, https://jdaeyun.github.io/method-trace/, and the
  README is short: the details are on pages for each task.
- The rules of the bundled profiles are the same.

How this release reads PDFs next to 0.6.0 is in
[docs/pdf_vs_xml.md](docs/pdf_vs_xml.md). Accuracy of the judgements on new
papers has not been measured yet.

All changes:

- New command `methodtrace annotate`: judge papers in the browser, with the paper beside the items
  and their definitions. Every answer is written at once to a CSV file, which `compare` reads like a
  workbook. It takes papers, or draws them from a batch run as `workbook` does. The page has nothing
  of what the tool found. It can look for words in a PDF. `--html` writes the page to one file, for a
  person without Python, who sends back a CSV; `--task` writes a task file for the same page on the
  web site. Words selected in the paper become the evidence of an item, with their page or heading.
  "No" asks for a comment only, and an "unclear" without a comment is marked. The workbook stays. (December 2026)
- New command `methodtrace agree`: how far two or more people who judged the same papers agree, for each
  item: agreement, Cohen's kappa, Krippendorff's alpha, and the agreement on yes and on no by themselves, with 95% intervals.
  `--final` starts a file of the final answers. What all gave is filled in; `annotate` shows the rest, with what each had
  said and the paper, and `compare` takes the file. What each person had said stays in it. (December 2026)
- The annotation page opens at the first paper that is not done also when the ones before it are not eligible. (December 2026)
- `export` no longer stops at a PDF that batch could not read. A sentence that stands in the PDF in several pieces is marked at
  its longest piece and around it; before, its first words could be marked where they stand by themselves. (December 2026)
- `upgrade-workbook`: when an item was renamed and both the old and the new one are filled, the comment names the answer that is
  not copied; before, it was left out without a word. (December 2026)
- Annotation page without Python: "Save CSV" has every answer also when the browser cannot keep them. The page and task files have only the
  name of the items file, not its folder: with an items file of your own, give `--items` for the CSV that comes back. (December 2026)
- `map --eligible COLUMN`: rates among the eligible papers only, when a person says of each judged paper
  whether it is eligible. The judged papers are drawn from those a filter kept and from those it left out, so its
  errors are corrected. `screening.csv` says how many eligible papers the filter missed. An items file
  can mark one item with `eligibility: true`; `annotate` asks for nothing else once it is "no". `rates_ppi.csv` has two more
  columns, `judged_eligible` and `eligible_share`, empty without `--eligible`. (December 2026)
- `upgrade-workbook` moves a CSV of `annotate` to a new items file too. (December 2026)
- The project has a web site, https://jdaeyun.github.io/method-trace/: the README and the pages of
  docs/ about the latest release, the annotation page and the viewer. The texts stay in docs/.
  (December 2026)
- `compare` with a CSV file needs no openpyxl. `annotation_guide` of an items file can have
  `outside_methods: true`: ask whether an item is reported only outside the scope. (December 2026)
- docs/pdf_tools.md compares PyMuPDF4LLM 2.3 too, on the same 200 papers and with the same
  measures. It was added after the results of the others were known; their values have not
  changed. `evaluation/other_tools.py convert pymupdf4llm` reads its JSON. PyMuPDF4LLM is not
  part of MethodTrace and nothing of it is used (AGPL). (December 2026)
- PDF tables full of text, such as the tables of included studies or of findings in
  reviews of qualitative research, keep their rows better. Before, a row whose cells have
  different numbers of lines was often cut into several. Now lines nearer to each other than
  the rows are joined also when most columns have a second line, if the texts go on. When all lines are
  the same distance apart, the rows are found from how the cells are set: starting together
  at the top, or around one middle. The name of a group of rows in the middle of the table
  ("Quantitative studies") is a row label and stands in `row_group`; before, it was a cell of another
  column. The rows of `tables.csv` can differ from 0.6.0. (December 2026)
- The README is short now (from 1155 lines to about 200): what the tool does, a quick
  start from papers to rates, and a table of what to read for which task. The details have moved
  to new pages with nearly the same words: docs/batch.md, tables.md, rates.md, profiles.md,
  pdf_reading.md and evaluation.md; running from the repository and checking a rule change
  are in docs/architecture/development.md. (December 2026)
- docs/rates.md is rewritten: it follows the steps (choose the estimate, judge a sample,
  compare, map), and the options, columns and output files are tables. The
  width of the interval of phi is given for common and for rare items, not as one average.
  The part on rates in docs/architecture/outputs.md no longer
  repeats the formulas of docs/statistics.md. (December 2026)
- docs/statistics.md says more on why the rates are not estimated with a Bayesian model: what
  the priors do to rare items, and how much narrower the interval would be. (December 2026)
- The browser viewer shows the evidence in the PDF: choose the folder with
  the PDFs, and the page stands beside the sentence, with the sentence
  marked. The HTML file holds no PDFs; someone else sees the same with their
  own copies, found by their SHA-256. New option `export --pdfs FOLDER` for
  PDFs that have moved. PDF.js (Apache License 2.0) is part of the package
  now, and the viewer page can send no requests. "Your check" is said to be
  a note for reading, not a measure of accuracy. The JSON has
  `schema_version` 4: `places`, `file_sha256` and `file_size` are new, and
  `file` is the name without the folder. The viewer is tested in Chromium,
  Firefox and WebKit. (December 2026)
- The viewer shows the tables as they were read beside their page, with the
  table framed, to compare them before use: `export --tables`, after `batch
  --tables`. A note on each table ("usable", "needs correction") can be
  exported as CSV. The pages can be turned, for tables printed sideways. In
  the JSON each paper has `tables` (empty without the option). tables.csv
  has four new columns at the end, `left`, `top`, `right` and `bottom`: the
  place of the table on its page. (December 2026)
- docs/pdf_vs_xml.md and docs/pdf_tools.md give the results of this release on the same
  papers. The text of all of them is read as by 0.6.0; the rows of a few tables are better. (December 2026)

## 0.6.0 - 2026-12-29

The largest changes since 0.5.0, with what to change in your own work:

- Tables of PDFs are read by more rules: tables turned sideways, tables over
  several pages or side by side, headings over several columns or set up the
  page, and rows with few cells. Sections, legends and running headers are found
  better too. Sentences, parts and the rows of `tables.csv` can differ from
  0.5.0. Read the papers of one study with one version.
- New column `row_group` in tables.csv and values.csv: the names a row of a
  table stands under ("Sex" for "Male"). Scripts that read columns by their
  position need a look.
- `methodtrace parse`: the JSON says where each table and figure of a PDF stands
  on its page, for programs that look at pictures.
- A profile that cannot be used is refused when it is loaded, with the file and
  the place. `not_parts` under `values` now works; before, it had no effect.
- `methodtrace map --cluster` warns by the clusters that have the rarer value.
  The numbers are the same.
- The rules of the bundled profiles are the same.

How this release reads PDFs next to 0.5.0 is in
[docs/pdf_vs_xml.md](docs/pdf_vs_xml.md). Accuracy of the judgements on new
papers has not been measured yet.

All changes:

Reading of PDFs (December 2026):

- The legend of a figure is read to its end more often: over a raised or
  lowered letter, in letters of another size than its title, in the size of the
  running text when it reads like a legend, and on the next page when it fills
  its own. Before, the rest of such a legend was in the Results, the Methods or
  the references.
- The names of axes and panels just outside a drawing are the figure's.
- More running headers and footers are left out: those with their words in
  another order on even and odd pages, and all of them at the end of a page with
  more than three. Before, such a line could be the last row of a table or stand
  within a sentence that goes on to the next page.
- Tables: a line under a table that starts with the mark of a note ("a Data were
  ...", also a raised letter or number) is a note, without a line over it too.
  Before, such notes were often the last row, and their words could join columns.
- Tables: the table's own DOI, which PLOS prints under each table, is a note.
  Before, it was sometimes the last row or part of its name.
- Tables: a cell that closes a bracket goes to the row in which the bracket
  opens.
- Tables: the distance between lines decides more rows. A line as far below as
  the rows are apart is a row of its own when a new text starts in it; a nearer
  row is joined to the row above when more of its cells go on than start. Before,
  rows with few cells were often left in the row above, and rows with cells of
  several lines were cut.
- Tables: a heading over several columns gets all of them more often: over a rule
  that crosses the whole table, over a first row of names ("N", "M (SD)") that
  is in the body, and in the middle of columns without a name.
- Tables turned sideways are read better: all pages of a long one, also those
  without a caption; the direction of the rows when more lines of the page run
  another way; and headings that run up or down over the columns, in tables that
  are not turned too. Before, only the first pages of some were tables, and such
  headings were missing.
- Tables: a table that ends with "(Table 1 continues on next page)" and has its
  caption under the last part, as in the Lancet journals, is one table with that
  name, with the row of headings over its top rule.
- Tables: two parts of a table side by side in the columns of a page have their
  own rows. Before, the first one had the rows of both.
- Tables: a heading over others with no rule between is in a header row of its own.
  Before, both were in one row and lay over each other. The headings beside them
  reach over both rows (`row_span`).
- Tables: a line over the headings ("Number of patients") under the first rule of a
  table is a heading when the rule is a few points away too. Before, it was taken
  for the rest of the caption and stood at the end of the table as a note.
- Tables: a heading at the left edge of its column stands over the columns right
  of it that have no heading. Before, only one in the middle of them did.
- Tables: a heading of one column in two lines beside a heading of one line is not
  taken for a heading over both columns. A second row of names in bold under a
  rule is part of the header, also over columns of words.
- Tables: the title of a group of rows in bold is a row of its own when it stands as
  near to the next row as the lines of a cell.
- One more font whose minus sign was read as "2" is known.
- "Associated content", "Additional files" and "Supplementary files" are
  headings of the back matter, in XML too. "Author affiliations", "ORCID",
  "Twitter", "Contributors" and a few more are so in the second half of a PDF.
- Fewer lines are taken for headings that are none: the roles in a statement of
  contributions ("Data curation"), what journals print on their pages ("Contents
  lists available at ...", "Check for updates", "Open access" and the type of
  the article on page 1), formulas, and parts of sentences or of table rows.
  Before, such a line started a section, and "Funding acquisition: NAME" could
  count as a statement on funding.
- A heading over two to four lines is joined also when its letters are a little
  smaller than the text, in another font.
- A reference list printed before the Methods (journals of the Nature family), also
  without a heading, is references, and the Methods after it are methods. Before,
  a list without a heading was part of the Introduction or the Discussion.
- A sentence that small print interrupts at the foot of a column (a footnote,
  the licence, the note of a table) is whole; the small print has rows of its own.
- The legend of a figure alone on its page is read to the end of the page in
  whatever letters, and on the pages after it. The letters of panels and scale
  bars beside a photograph are the figure's.
- In papers with run-in subheadings ("Sample. We asked ..."), a heading in the
  look of the part headings with a name the tool does not know starts a part of
  its own ("other").
- Tables: a value that starts with a minus sign, a dash alone and a number like
  ".05" can start a row, as other values do. A cell that stands over several rows
  ends at the right one when rows below it are joined. A heading over columns
  without a name gets the right ones when two header rows were joined, and one
  over a rule is no longer held back by the headings under it.
- A heading may start with a name of four small letters ("circRNA ...").
- Tables over several pages: a page that shows fewer columns, because one is empty
  or has long texts, is read with the columns of the others where they fit.
- New column `row_group` in tables.csv and values.csv, and in the JSON of
  `methodtrace parse` and `methodtrace export`: the names a row of a table
  stands under ("Sex" for "Male"), for XML and PDF, also when the table writes
  the levels in a second or third column. Row labels, matching and
  judgements do not use it.
- Tables: rows that the tool took for running heads or running text are in their
  table again: a row that stands in several tables of the paper ("Total 120
  100.0"), and long texts beside each other between the rules of the table.
- Tables: a heading in two lines in the middle of its columns is one heading.
- `table_check` has a new reason, "texts that go on in the row below (rows
  cut?)". More tables that were read wrongly are marked.
- A table's caption is found also when it stands close under a line of text that
  ends with a hyphen.
- A page whose right column comes first in the file is read left column first.
- A paper without Results and Discussion but with chapters by topic between its
  Methods and its Conclusion: these chapters are parts of their own ("other").
  Before, they were in the Methods.
- More pieces of formulas are no headings ("P(t) +"). "Endnotes" and "Funding
  support and author disclosures" are headings of the back matter, in XML too.

Other changes. Checked on papers used for development: with these alone, the
text, the tables and the judgements are the same as with 0.5.0.

- `methodtrace parse`: the JSON says where each table and figure of a PDF stands
  (`bbox`, `caption_bbox`, and `pages` with the size of each page), so that
  another program, such as a model that reads pictures, can look at just these parts
  of the page ([docs/parsed_papers.md](docs/parsed_papers.md#where-tables-and-figures-stand)).
  A figure whose drawing is not found has null. The other commands, and `parse`
  with Markdown as output, do not look for boxes; their output and speed are the same.
- A profile that cannot be used is refused when it is loaded, with the file and
  the place: broken YAML, a list where a mapping belongs, an entry without a
  name, a missing key, a pattern that is not valid, `parts` of a value that is
  not a list of parts. Before, such a profile could stop a run with a Python
  error while papers were read. `ordinal_context` is needed only by stages with
  `ordinal_patterns`.
- A pattern that is no text (also `false` or an empty list), and a list of patterns written as one text, are
  refused as well. `not_parts` of an entry under `values` is now used; before,
  it had no effect; the rule book names them too. A profile without `version` can be used.
- A tool named twice in a sentence, both times with steps the tool cannot
  choose between: `use_candidates` has the steps of both. Before, those of the
  second were left out.
- An error of the tool in reading a table without a caption is now also in
  `table_check`, as for tables with one. The note in papers.csv names it also when
  the text checks of the same paper fail. `--stop-on-error` stops at such an
  error also if it comes from pdfium, and `batch.read_one` also when it is
  called without `checks`.
- `methodtrace batch --supplements`: a PDF supplement is read with the
  profile's `table_text` and `pdf_reading`. No bundled profile sets them.
- `methodtrace rulebook` works with items that name a tool without a use, or all
  tools, and with stages without a name. `methodtrace workbook` works with items
  without a group. The rule book has no empty chapter and shows the tools once.
- `methodtrace run`: the warning that a paper has no Methods part is for profiles
  that read only the Methods; for others it is a note. `batch` counts "papers",
  not "PDFs", with a note on their reading.
- PDFs: a table that could not be read at first, but then by its rules, no longer
  has the error of the first reading in `table_check`. The last lines of a reference
  list that goes on after a page with a figure are not taken for its legend.
- PDFs: a table is no longer lost when a heading set up the page is drawn twice in
  the same place (as some software does for bold letters). A table turned sideways of
  which only a few rows were found gets the lines beside it, never small print lower on
  the page. "(eTable 1 continues on next page)" is known as "(Table 1 ...)" is.
- `row_group`: a label over several rows whose first row has no other cell is not taken
  for the title of the rows below.
- PDFs: a font's `/ToUnicode` table with spaces between its digits is read.
- PDFs with drawings of thousands of parts, such as the points of a figure, are read
  faster.
- PDFs are read in about 6% less time, with the same output: the characters of a line
  are gone through fewer times.
- `docs/statistics.md`: the term 2 / n^2 of the PPI++ interval follows the idea of the
  interval of Bonett and Price (2012), not of Agresti and Min (2005), which adds
  half as much. New: how far the term also covers the estimated lambda. No number
  changes.
- `docs/statistics.md`: where the parts of the PPI++ intervals for strata and clusters
  stand in the literature on survey sampling: the one lambda of all strata and the
  combined regression estimate (Cochran, 1977), the small-sample terms and Kish's
  effective sample size and design effect, clusters of different size (Bell and
  McCaffrey, 2002), the shares of the strata as estimates (Binder, 1981). It says
  where the term for clusters is too small, and why the lambda of PPI++ is kept and
  not that of a regression estimate. For co-occurrence: what the matrix of the
  small-sample term stands for and what it ensures, and the source of the interval for
  ratios (Fieller, 1954). New limits: the 2 of the term is for 95% intervals, nothing
  is guaranteed for finite samples, and with few journals, rates that differ much
  between them, a rare item and nearly all papers judged the coverage of the cluster
  interval can be as low as 0.80, lower than stated before. No number in the output changes.
- `map --cluster`: the note warns of an interval that may be too narrow by the clusters
  that have the rarer value (the item, or its absence): fewer than 5, counted as the
  effective clusters times the rate. Before, it warned below 50 effective clusters,
  also for common items, and not for rare items in more clusters. The numbers are the
  same; below 10 effective clusters there is still no interval.
- README: what is not read: formulas, LaTeX source and other files than PDF and JATS XML,
  figures, and other languages than English. (December 2026)
- `evaluation/tables_vs_xml.py`: the parts of a table that goes on on the same page
  are compared one by one; before, their rows were mixed. `other_tools.py`: the cells
  of Docling are put in the order of the rows, which this needs.
- docs/pdf_vs_xml.md and docs/pdf_tools.md give the results of this release on the
  same papers; docs/pdf_vs_xml.md has those of 0.5.0, 0.4.0 and 0.3.0 beside them.
  The advice on which tool suits which work follows the new results.
- `methodtrace map`: an interval of a ratio whose denominator lies exactly at the
  edge of its own interval has its second end (`ppi._ratio_interval`).
- `methodtrace profiles`, `map` and other commands that read no papers start
  faster: only the modules of the command are loaded.
- The review page says that a file is not complete when items or evidence are
  missing in it, instead of staying empty. It refuses a file with no items, and a
  file that cannot be opened leaves nothing of the one before.
- Scripts in `corpus/`: a download that was cut off is tried again, a file that
  does not exist is not, and the wait a server asks for is kept (new
  `corpus/web.py`). Only PMC ids name files; they may be in small
  letters. draw_years.py takes no journal from the
  text of an XML without a front.
- `evaluation/speed.py`: the time no longer has the count of the pages (about a
  thousandth of a second per paper). other_tools.py refuses a run that is not given as NAME=RUN.
- CI runs `methodtrace parse` of the installed package.

## 0.5.0 - 2026-12-28

The largest changes since 0.4.0, with what to change in your own work:

- New: `methodtrace parse` gives the text of papers by part and section, with
  tables, as JSON or Markdown for other programs.
- New: `methodtrace map` corrects the answers of any tool, also scores from 0
  to 1 such as an LLM's probability of "yes".
- Renamed: `qc_review.csv` is now `reading_notes.csv`, and in papers.csv the
  columns `qc`, `qc_reasons` and `qc_...` are `reading`, `reading_notes` and
  `reading_...`. Change scripts that read the old names.
- `methodtrace map` now stops with a message at values that it left out
  without one before.
- `methodtrace map --reference`: intervals of phi near 1 or -1 and those of
  `--cluster` with few journals were wrong and are corrected, and `gain`
  compares with the Wilson interval of the judged papers. Make such maps again.
- Text and tables of PDFs are read by more rules, and boxes of XML files are
  read in full. Sections, parts, column headings, row labels and the rows of
  `tables.csv` can differ from 0.4.0. Read the papers of one study with one
  version.
- The rules of the profiles are the same. Reading a PDF takes about as long
  as with 0.4.0.

How this release reads PDFs next to 0.4.0 is in
[docs/pdf_vs_xml.md](docs/pdf_vs_xml.md). Accuracy of the judgements on new
papers has not been measured yet.

All changes:

### Added

- `methodtrace parse`: the text of papers (PDF or JATS XML) by part and
  section, with tables, as JSON or Markdown, for other programs such as an
  LLM. `--parts methods,tables` cuts out parts; every sentence has an id, so
  that evidence can be checked. A paper without a Methods part is named and
  marked. MethodTrace itself still contains no LLM
  ([docs/parsed_papers.md](docs/parsed_papers.md), December 2026).
- `methodtrace map` takes scores from 0 to 1 as the tool's values, for example
  an LLM's probability of "yes" or the share of "yes" in several runs, for
  PPI++ rates, differences and co-occurrence and for the DSL input
  ([docs/statistics.md](docs/statistics.md#scores-in-place-of-01-values)).
  Results with 1 / 0 values are the same as before.
- `methodtrace compare --reference-table` also writes the items without a
  `match`, which no rule looks for, so that a judged sample can correct the
  answers of another tool on them.

- papers.csv has a new column `reading_lost_letters`, and `reading` is `note`
  when a PDF's font gives joined letters as another sign or as none ("(is" for
  "This", "signi cant" for "significant"). Such a text looks normal to the
  other checks and was "ok" before. (December 2026)

### Changed

- An error of the tool in reading a table no longer loses the whole paper. The
  paper is read, the table has no cells and says so in `table_check`, and
  papers.csv has a note that names the error. `--stop-on-error` stops at it.
  (December 2026)
- For those who import the code: the modules `pdf_text`, `pdf_layout` and
  `table_grid` were split. Sentences are now in `sentences`, headings and parts
  in `pdf_headings`, `pdf_front` and `pdf_sections`, lines and tables of a page
  in `pdf_lines`, `pdf_captions`, `pdf_tables` and `pdf_tags`, and the parts of a
  table in `table_columns`, `table_rows` and `table_heads`.
  `extract_sentences` and `read_layout` are where they were. The results are the
  same. (December 2026)
- `methodtrace map` says in its help, messages and the README that any CSV with
  `paper_id` and one column per item will do. 1.0 and 0.0 are read as 1 and 0,
  NA and nan as empty. A value that is not a number from 0 to 1 in an item
  column, a score or an unknown word in `--reference` or `--known`, a
  reference without any item of the table, and a row with more cells than the
  header now stop with a message (before, such cells were left out without
  one). Columns without any number from 0 to 1 are no longer mapped as items.
- The README starts with what MethodTrace does, what it does not do, how it
  works with other tools and how it reads PDFs. It says who made the decisions
  and which AI tools helped.
- PDFs: addresses, correspondence, dates and licences at the foot of page 1
  no longer stand in the middle of the abstract or the introduction. They
  are read as part of the title page, and the sentence that they
  interrupted is whole again.
- PDFs: more headings are found: bold headings at the start of a paragraph
  without a full stop, headings of several lines in a look that no other
  heading of the paper has, numbered subheadings that end in a full stop or
  a question mark, and the titles of boxes ("Key messages"). A box stays
  text of the part that it stands in.
- PDFs: the space between lines helps to find headings. Headings over
  several lines are read as one, also when a line is not filled or another
  heading stands right above. A line in letters of its own with space over it
  is a heading, also one of a single word. Headings at the start of a
  paragraph that go on in a second line are read as a whole.
- PDFs: a heading right under a table is a heading of the text and no longer
  the last row of the table.
- PDFs: the first heading after the keywords starts the text, also with a name
  of its own ("VIDEO TRANSCRIPT"). "■ THEORETICAL FRAMEWORK" and
  "(2) METHODS" are read as headings, and rules drawn with dashes are no text.
- PDFs: short forms and their meanings in a list on the first pages
  ("Abbreviations and Acronyms") are no longer read as headings.
- PDFs: the text after an abstract is found by its letters when it has no
  heading: another font of the same size, or a drop capital after a note of
  the title page.
- PDFs: "Peer review information" and "Provenance and peer review" are back
  matter. The same holds for XML files.
- PDFs: bold rows of tables are known in more fonts (names that end in ".B"
  or "-Bd"), so more header rows and row labels are found.
- PDFs: more cells of tables have the right column heading. A heading over
  three or five columns is known when the names of the other columns stand a
  line lower, one heading in the first line over a full rule is the heading of
  the whole table, and lines under the rule that go on with the headings
  belong to them. "Yes (n (%))" is a heading, also in XML files.
- PDFs: more rows of tables are whole and have the right label: labels in the
  middle of three or five rows, the number of a reference under the authors,
  rows that only go on with the texts of the row above, and indented labels
  that are mostly ages.
- PDFs: lines that a journal draws in short strokes, one for each cell, are
  seen as the lines they make, so more tables have the right columns and
  header. In tables with vertical lines, these lines show the columns, a
  heading takes all the columns of its box, and a text that runs over a line
  is two cells. A row of headings over the row that names every column, and
  classes such as "10-19" as the names of columns, belong to the header.
- PDFs: a note in small letters under the last rule of a table stays with the
  table also when the rows were found by the table's rules.
- Tagged PDFs: headings, their columns and row labels that the tags leave out
  are taken from the positions on the page.
- PDFs: signs that the font does not name are read by their shape: − = + ± ×
  < > ≤ ≥ without a Unicode value, or given as another character ("9" for
  "×", "]" for "=") in a font of signs. The signs of known fonts are read as
  before.
- PDFs are read as fast as in 0.4.0 (about 0.4 seconds per paper) in spite of
  the new steps: pdfium is asked about the characters of a page in fewer and
  shorter calls. This changes nothing in the results.
- The checks of PDFs have other names, because they are a record of the
  reading and not a list of papers to check by hand (README.md): with a random
  judged sample the errors in these papers are corrected with all others.
  `qc_review.csv` is now `reading_notes.csv`. In papers.csv, `qc` (ok / check)
  is `reading` (ok / note), `qc_reasons` is `reading_notes`, and the other
  `qc_` columns start with `reading_`. What is checked and the limits are the
  same. A script that reads the old names must be changed;
  `evaluation/pdf_xml_report.py` reads the results of older versions, too.

### Fixed

- `methodtrace map --reference`, co-occurrence: the interval of a phi near 1 or
  -1 could be -1 to 1, or miss the true value. For two items that always come
  together (rates 0.3, 200 judged papers) it is now 0.95 to 1. All intervals of
  phi change a little: they are Fieller's instead of the normal one on Fisher's
  scale. (December 2026; formula and simulation: docs/statistics.md)
- `methodtrace map --cluster`: the interval was too narrow for items that none
  or only a few of the judged papers have, or on which the tool rarely errs,
  when the papers come from few journals. With 20 judged papers from each of 12
  journals and none with the item, it ended at 1.3%; now at 5.8%. The
  small-sample term counts judged journals and papers, 2 / (n x G), instead of
  papers alone, 2/n^2. With a journal for every paper nothing changes.
  (December 2026; the term was chosen with simulations, docs/statistics.md)
- `methodtrace map --reference`: the interval of the judged papers alone
  (`sample_ci_low`, `sample_ci_high`) is Wilson's, the one you would use without
  a tool, and `gain` compares with it. Before, it had the small-sample term of
  PPI++ and was wider than needed with few judged papers, so `gain` made PPI++
  look better than it is. `gain` can now be below 1, and the note says so. With
  `--strata` the interval is as before and `gain` compares the two intervals
  too. The PPI++ rates and intervals (`ppi_` columns) are
  unchanged. docs/ppi_coverage.md is computed again. (December 2026)
- PDFs: a paper with a tagged table of which one row alone lies on the page
  could not be read ("unsupported operand type(s) for +: 'NoneType' and
  'int'").
- `methodtrace parse`: the notes of a table went to another one or were lost
  when a table has no label or the parts of a continued table have the same
  one, and the caption of a table without a label was given as a figure. A table
  printed as a figure is among the tables also as "eTable 1", "S1 Table" or
  "Extended Data Table 1". With `--jobs`, a run that is stopped ends its
  processes at once.
- PDFs: a sign that a font does not name is read by its shape also when an
  earlier page has it in turned text; a font's table of characters is read right
  when it has codes for several characters ("ffi") or lists; joined letters are
  also looked for when the first character of a page was not read.
- PDFs: the first heading after keywords at the top of a column is found.
- `methodtrace map --strict --by COLUMN` refuses a column of scores as a group,
  as without `--strict`. `cluster_lambda` is 0 when the scores do not differ
  within the strata.
- `methodtrace compare --reference-table` leaves out retired items.
- PDFs: in fonts without Unicode values, "n = 45" could be read as "n  45" or
  "n=45". The sign and the spaces beside it now stay.
- XML files: boxes among the floats at the end of the file (`floats-group`)
  were not read. Their text now has the part "other", because their place in
  the paper is not known. The title of a box was not read either; it is now
  the section of the text in the box.
- XML files: paragraphs in the caption of a box (`<boxed-text>`) were not
  read.
- PDFs: in a tagged table with another number of columns than the page
  shows, a heading could be set over columns that the table does not have.
- PDFs: a row of a table such as "Yes | No | Yes | No" or "Ref | NS | Ref |
  NS" under an empty label is no longer read as a header row, and a heading
  over the labels no longer stands over the columns of values as well.
- PDFs: the first line of a column was taken for a part of the caption at the
  end of the column before when both have letters of one size.
- PDFs: a numbered heading with a full stop is also found when its first
  subheading follows ("2.3. Water." over "2.3.1. Rain.").
- PDFs: short strokes that make a rule are joined also when they differ by a
  hair in height.
- A PDF without a line of 30 characters could stop with a division by zero.
- A PDF was not read ("min() iterable argument is empty") when two numbers
  of a numbered list stood on one line of a table's first column.
- PDFs: in some files the letters fi, fl, ff, ffi or Th that are set as one
  sign were read as their first letter only ("signifcant", "confict of
  interest", "Tese") or as an unreadable character. They are read in full
  now, also in tables printed sideways, so that rules that look for such
  words find them.
- PDFs: column headings of tables that were lost are kept: the same headings
  in table after table were taken for a running head, a line of headings
  under a rule for the rest of the caption, and headings to the right of a
  short caption for its next lines.
- PDFs: the lines of a caption with a rule under every line stay together,
  and the first row of values under a heading alone is no longer a part of
  the header. Headings set off the middle of their columns, and two lines in
  the middle of the table, stand over the right columns.
- PDFs: headings of two lines beside an empty first column ("Median" over "%
  (n)") belong to the header, and "n (%)" stays with the heading that it ends
  when that is wider than its column.
- PDFs: two rows of a table that were read as one are two: a short label with
  another one under it ("Gender" over "Male"), and lines that have a text in
  every column.
- Tagged PDFs: headings that the tags set over each other, or over the row
  labels, take the columns that they have on the page, and a header row under
  an empty first column is no longer read as the first row of values.

### Documentation

- docs/pdf_vs_xml.md and docs/pdf_tools.md give the results of this release
  on the same papers; docs/pdf_vs_xml.md has those of 0.4.0 and 0.3.0 beside
  them. The advice on
  which tool suits which work follows the new results: Docling is no longer
  named as the choice when tables matter most.

## 0.4.0 - 2026-12-27

The largest changes since 0.3.0, with what to change in your own work:

- Tables of PDFs are read by many new rules: which lines belong to the
  table, its columns and rows, and which columns a heading stands over. The
  same PDF can give other rows in `tables.csv`, and other headings and row
  labels beside a hit in a table.
- Tables of XML files: labels that the file writes as indented, and headers
  that it does not mark, are now found.
- Text of PDFs: fewer lines are taken for headings, more signs and garbled
  letters are read, and letters nobody sees (white ones, for example) are
  left out. The words, parts and sections of a paper can differ from 0.3.0.
- The columns of the output files, the options and the rules of the profiles
  are the same. Read the papers of one study with one version.
- Reading a PDF takes about as long as with 0.3.0: the new rules for tables
  use up what was saved elsewhere.

How 0.4.0 reads new papers has not been measured yet: docs/pdf_vs_xml.md
and docs/pdf_tools.md give the results of 0.3.0. Accuracy of the judgements
on new papers has not been measured either.

The code on the main branch after 25 December 2026 still called itself
0.3.0, although it was not the release. Output made with it cannot be told
from that of 0.3.0 by `tool_version`; make it again with 0.4.0.

All changes:

- PDF reading: fewer lines are taken for headings that are none. An ORCID,
  web or e-mail address, the dates of the paper ("Received 12 December
  2022"), an entry of a list of abbreviations, and the title, authors and
  article kind above the abstract on page 1 are now rows of their own
  without a section. No item answer changed on the development papers.
  (December 2026)
- PDF tables: a heading that goes on in the next line ("Control" / "(n =
  45)") is one header cell; a label that is only a bracket ("(IQR)") and a
  value under an open "±" go on with the row above; rows with few values
  under a row with many are no longer joined, nor are the rows of a list of
  two columns; and a first row of data above the rule under the header is no
  longer part of the header. (December 2026)
- PDF tables: a heading in the middle between several columns stands over
  all of them without a rule under it (by the places of the values below);
  the headings of a column are read from top to bottom; two columns of
  values are two also when a long text lies over both; the rest of a cell
  in the next line ("16" / "(29.6)") goes on with it; each running number
  of a list is a row; and a raised sign stays with its word ("R2", not
  "2 R"). (December 2026)
- PDF tables: rows are found by their cores as columns are. The lines of
  a cell that lie around the line of its row ("House of" / values / "the
  school") are one cell; a label halfway between several rows is one cell
  over them, also without rules; a row is cut where a column goes on after
  an empty line; lines nearer to each other than the rows are joined in
  more tables, but not a line that must be a row of its own; and names in
  a later column, each with its values, are rows ("Men | 21" / "Women |
  22" beside "Sex"). (December 2026)
- PDF tables: a table is also looked at as a whole. The lines with the
  most texts, over its whole width, show how many columns it has, and the
  columns of values, over its whole height, show its rows. Lines that lie
  outside a table on the page leave it (running heads, text of another
  column, the notes of the table above), the end of a caption line set
  apart goes back to the caption, notes are also found by their first
  words, and a line "(Continued)" is no row. Headings such as "95%" over
  "CI", "No (n = 41)" and "Dose 3" are not taken for values, and a heading
  over several columns takes the columns after them that have none. In a
  tagged PDF, notes tagged as rows are notes, and a heading row tagged as
  a table of its own no longer takes the place of the table.
  (December 2026)
- PDF tables: fewer tables end too early. Rows in letters as large as the
  running text, which were taken for text, are read down to the last of
  the table's rules; rows of text and notes in the table's own letters
  stay with it. Several tables on one page with their captions under them
  each get their own rows. A table over several pages with its caption
  under the last part has that caption on all its parts, and a part at
  the top of a page continues the table before also when other tables
  stand under it. A caption right under the last row of a table is found,
  and so is a number alone in a line inside a table when it is long.
  (December 2026)
- PDF reading: garbled letters are read on more pages. A font without
  Unicode values whose glyph numbers follow the standard order was read
  only on pages where it has running text; now tables, references and
  headings in it, and in the other fonts of its family, are read too.
  (December 2026)
- PDF reading takes less time, with the same output: fonts are looked up
  once for a page, and the boxes of characters, line numbers in the
  margin and the columns of a table's pieces are found with less work.
  Each step of the tables was taken out in turn and put in another order:
  the order stays as it was. (December 2026)
- PDF tables: columns set close to each other ("0.050 0.567") are read as
  two, by the spaces that are wider than those between words, and so are
  two columns whose gap is closed by a heading over both. A label with a
  bullet no longer swallows the cell after it. A rule between two lines
  with cells in several columns ends a row, and cells of two lines beside
  cells of one line, all centred, are one row. (December 2026)
- PDF reading: signs are read in more fonts that give them as other
  characters or as unknown: "=" ("n = 17"), the dash of a range ("0.8–1.2",
  read as "0.8e1.2"), minus, plus, "±", "≤", "≥", arrows and others, checked
  against the XML of the development papers. (December 2026)
- PDF tables: headings over several columns take all the columns that are
  named under them, a row with the sizes of the groups ("(n = 45)") under the
  rule belongs to the header, and the lines of a tall label beside rows of
  values are one cell. (December 2026)
- PDF tables: when the rows below the header are looked at for columns whose
  gap a heading closes, the lowest line of headings counts with them.
  (December 2026)
- PDF tables (December 2026), each change tried on its own against the XML
  of the development papers:
    - headings over one rule stand over all named columns under it, all in
      the middle of their columns or all at the left; a heading alone over
      a rule over the table, in its middle, stands over the whole table;
    - the rest of a heading over several columns behind a raised letter
      ("servings", "/week)") is no longer a heading of its own;
    - "95% CI" over two columns of values, the second without a heading,
      stands over both limits;
    - a cell that stands for several rows keeps its further lines ("Age of
      respondents" / "(years)"), which were labels of the next rows.
- PDF reading: white letters with nothing drawn under them, and letters
  without any colour, are not read. Some publishers line up the numbers of
  their tables with white digits ("4 (9.3)" was read as "4 (69.3)"), others
  leave notes of their software on the page ("Vol.:(0123456789)"). White
  letters on a coloured box or a picture are read as before. (December 2026)
- PDF tables: the form of the numbers shows where a cell ends. A number
  after a whole value ("0.41 [0.22, 0.60]", "48.2 ± 11.5") and a decimal
  after a decimal are the next cell; numbers side by side in four lines or
  more are two columns, also when a heading or a text in the middle lies
  over both; and the rest of a number after a line break ("61.50 (52.10," /
  "70.90)") goes back to it. (December 2026)
- Tables of XML files: an empty first column that is only the indent of the
  labels ("Sex" over two columns, "Male" and "Female" in the second) is no
  column of its own, so that "Male" is the label of its row; and in a table
  that marks no header, the first row is the header when it names columns
  of values. (December 2026)
- PDF tables: the indent of the labels is no column of its own either; a
  text in the second column under a group row is the label of its row (in
  XML files too); and a last column with a number in one or two lines is a
  column when it has a heading of its own. (December 2026)
- `corpus/media_text.py` reads PDF supplements without the letters nobody
  sees (white ones, for example), as `batch.py --supplements` does.
  (December 2026)
- docs/statistics.md: what a tool that agrees little with the reference
  costs (after Mani et al. 2026, with a simulation), and a Bayesian
  estimate that was tried and left out (Kim & Steele 2026). PPI++ is
  cited as published in The Annals of Applied Statistics. No formula
  changed. (December 2026)
- New page docs/pdf_tools.md: MethodTrace 0.3.0, GROBID, Docling and plain
  text on 200 of the papers of docs/pdf_vs_xml.md, with the time per
  paper and which tool suits which work. New script
  `evaluation/other_tools.py`, which measures them with the same code.
  (December 2026)
- docs/pdf_tools.md: four measures more. The share of the tool's cells
  and tables that are right, the cells found with the decimal point and the
  signs kept, and the share of all headings that are right, without
  leaving out the title page and the end, which had helped MethodTrace
  most. The other values are the same. (December 2026)
- docs/pdf_vs_xml.md has new results: how PDF reading of release 0.3.0
  agrees with the XML on 2600 papers of 2016 to 2025, drawn at random
  after the release and not used to write any rule, by year, publisher,
  article type and tagged PDF, with the time per paper. They replace the
  numbers of the development papers there and in the README. The list of
  papers and all measures are in docs/pdf_vs_xml/. (December 2026)
- `evaluation/pdf_xml_report.py`: a group in which one journal has most
  of the papers gets the interval with papers as units (with a star).
  The one with journals as units was too narrow there. The values are the
  same. (December 2026)
- PDF tables: a note with numbers side by side or wide spaces is no longer
  cut into cells. A cell of several lines keeps the number of its rows when
  the first of them has a text of its own there, the rest of a number with
  the mark of a note ("12.3 ±" / "4.5*") goes back to it, and the indent of
  the labels is no column in tagged PDFs either. (December 2026)
- PDF reading: white letters with an outline in a colour are read.
  (December 2026)
- Fixed: `supplements.pdf_paragraphs` failed in the installed package (in
  no release), and `table_grid.build` with rules given by their
  heights only. (December 2026)
- PDF reading takes about 3% less time, with the same output: the marks of
  tagged PDFs and the drawings of a page are read with fewer calls.
  (December 2026)
- `tests/compare_tests.py`: of two checks with the same text it names the
  one that was changed. (December 2026)

## 0.3.0 - 2026-12-25

The largest changes since 0.2.1, with what to change in your own work:

- `transparency` is the default profile, and `annotation/items.yaml` is
  now `items_ts.yaml`. The profiles for evidence syntheses are on hold.
- `methodtrace map` corrects rates with PPI++ from a sample judged by a
  person (`--reference`), also by strata, for pairs of items and for
  papers in clusters. The accuracy tiers are gone: `item_tiers.csv` is now
  `item_accuracy.csv`, with other columns.
- PDF reading was largely reworked: headings and parts by their look,
  abstracts, back matter, table grids, signs without a Unicode value.
  Tables that look wrongly read are marked (`table_check`). The same PDF
  can give other parts, tables and hits than with 0.2.1.
- `batch --jobs N` reads several papers at a time.

Accuracy on new papers has not been measured yet.

All changes:

- papers.csv has a new column `qc_tagged`: whether a PDF says that it is
  tagged. (December 2026)
- New scripts to compare PDF reading with the XML on a new sample
  (December 2026): `corpus/draw_years.py` draws open access papers with
  both files at random for each year and article type;
  `evaluation/pdf_xml_report.py` gives the measures by year, publisher,
  article type and tagged PDF with 95% intervals; `evaluation/speed.py`
  measures the time per paper and names the computer.
- PDF tables (December 2026), tried against the XML of the same papers:
  when the header found is one cell alone, the row under it that names
  the columns is a header row too, in tagged and untagged PDFs; "No. (%)"
  is a heading, not the answer "no"; and `table_check` has a new reason,
  most columns without a heading.
- PDF and XML: joined letters ("ﬁ") and mathematical letters ("𝛘", "𝟏")
  are read as plain ones, and "TGF-ß1" or "Aß42" with a beta. German
  words keep their "ß". (December 2026)
- PDF headings (December 2026): a long heading at the start of a paragraph
  ("Isolation of ... and cytotoxicity assay: Tumors were ...") is found
  when two others of the paper are set like it; a heading may start with
  a name such as "mTOR"; "Abstract:" on the page after a title page
  starts the abstract.
- Versions: the code and the transparency and thematic synthesis profiles
  are 0.3.0, the GRADE-CERQual profile (draft) 0.1.0; no rule of a
  profile changed.
- `methodtrace map --reference ... --cluster COLUMN` (December 2026):
  rates and group differences by Cluster-Robust PPI++ (Broska and Howes
  2026) beside those by PPI++, for papers that resemble each other within
  a journal. New columns in rates_ppi.csv (`clusters`,
  `clusters_effective`, `cluster_rate`, `cluster_ci_low`,
  `cluster_ci_high`, `cluster_lambda`) and in differences_ppi.csv
  (`cluster_difference`, `cluster_ci_low`, `cluster_ci_high`), empty
  without the option. The PPI++ columns are unchanged.
- PDF tables, each change tried on its own against the XML of the same
  papers (December 2026):
  - the rest of a caption ("... of the study", "(continued)") is a note,
    no longer a column heading;
  - a second header row under a rule ("n | %" under "Men | Women") is
    part of the header; rows of data above the first rule are not, when
    the headings are bold;
  - a heading over a short rule spans its columns also when a line of
    other headings lies between;
  - a value beside its label is a cell of its own also when a few long
    labels reach into its column;
  - a row label over several lines is one label;
  - the rule between a caption and the column headings ends the caption
    (the headings, in the caption's size, had been read as its last
    lines), and a caption goes on down to that rule;
  - group headings that cross the gap between two columns no longer join
    them, and a column that still holds several is cut more than once.
- PDF tables that look wrongly read are marked (December 2026): the new
  column `table_check` in tables.csv and values.csv says why (no grid,
  wide spaces inside cells, rows with one cell, long row labels, as many
  header rows as body rows), and papers.csv counts them
  (`qc_tables_doubtful`).
- PDF: Greek letters that a font gives as Latin ones are read as printed
  (December 2026): "5 μm" was read as "5 mm", "χ²" as "c²", "TNF-α" as
  "TNF-a". By the font's name for fonts that were checked; a mu is also
  known by its shape.
- Transparency profile, funding (December 2026), each change tried on
  its own on papers with and without labels:
  - more wordings: "acknowledges (funding) support from", "thanks ... for
    a grant / fellowship", "for funding" after a list of funders,
    "financial support for this work was supplied by", "A.B. was funded
    by", a section "Financing information";
  - "This study was funded by" counts also under "Disclosures", and
    beside the funding of the open-access fee;
  - no longer counted: "Research funding: None declared", a line "Study
    funding" alone, "without the receipt of any grant", a name such as
    "Grant: c.grant@...", "supported by using a software", and licence
    or journal text read under a "Funding" heading;
  - "The institution of one or more of the authors has received funding
    from ..." is a competing interest, not the study's funding, also
    under a "Funding" heading.
- PDF headings: a line with an award or trial number ("NIH
  R01HL000001", "NCT01234567") or with "acknowledges" is not a heading
  (December 2026).
- PDF headings, each change tried on its own against the XML of the same
  papers (December 2026):
  - the line numbers of a manuscript (bioRxiv, medRxiv; every line or
    every fifth) are left out: "339 Results" was read as a numbered
    subheading and the part before it went on;
  - a heading over several lines is joined also in a subheading's look,
    when its last line starts the paragraph, when its first line ends in
    a colon, and when a Greek, raised or lowered letter in another font
    stands at its end;
  - "**Acknowledgments**—We thank ..." is split at the dash;
  - a question on a line of its own, set apart from the text, is a
    heading;
  - "Open access" over the column beside the text of page 1 no longer
    ends the Introduction: it goes on with page 2.
- More names of the parts, for XML and PDF alike, when they are the
  whole heading (December 2026): "Subjects and methods", "Experimental
  procedures", "Experimental section", "Results and analysis", "General
  discussion", "Conclusions and future work", "Study limitations",
  "Background and aims", "Glossary".
- PDF headings and parts, each change tried on its own against the XML of
  papers not used before (December 2026):
  - a heading of many words, alone on its line, is a heading; so is a
    run-in heading that fills its line;
  - headings over two lines are joined also in larger letters of two
    fonts and before a small letter, and a part name under another
    heading stays apart;
  - text that goes on behind a raised or lowered character ("m6A",
    "CO2") is no longer cut into two lines, and what stands before it is
    no heading;
  - part headings with a colon ("Results:") or a square before them, and
    headings with other names in the look of the part headings, start a
    part;
  - an abstract ends where the running text's letters start;
    acknowledgements in small print are back matter; a label
    "Background" in a figure is not the introduction.
- PDF tables, tried in the same way (December 2026):
  - rows whose cells go over several lines are joined by the distance
    between the lines, by the rules between the rows, and when a line
    only goes on with the values above it ("(0.89-1.10)" under "0.99",
    "0.17" under "82.30 ±");
  - in a paper with its captions below the tables, a caption no longer
    takes the table under it;
  - a part heading between the rules of a table without a caption stays
    a heading.
- Tests: a test is no longer changed to fit the code without saying so
  (December 2026).
  - The rules are in docs/architecture/development.md ("Changing a
    test"): a failing test means that the code is fixed; an expected
    value is never copied from the output; a check accepts one result.
  - `tests/compare_tests.py BASE` lists every check, input, case and
    measure that a change alters or takes out. Each needs a reason in
    `tests/CHANGED_TESTS.md`; the new job `changed-tests` fails a pull
    request without one and shows the old and the new text. It also finds
    a check whose text is the same but whose input comes from another
    statement now.
  - `tests/test_tests.py`: no check accepts "A or B" or cannot fail, and
    nothing stands after a test file's exit. It found five checks of
    `test_rulebook.py` that had never run (they pass).
  - All earlier changes of tests were looked through. Three tests had
    been given an easier input or the output as expected value; the first
    form is back and the code is fixed:
    - PDF tables: with one column of values, the rows beside a label over
      several rows ("Sex" beside "Women | 20" and "Men | 21") stay apart;
    - XML: TeX keeps the space after a sign ("I2 ≥ 50%", not
      "I2 ≥50%");
    - PDF: a short line that ends in ".[12]" is a sentence, not a
      heading.
    Four checks that accepted two results or a loose limit are exact now,
    and a case that had been taken out is back.
- A PDF takes about 13% less time (measured on 100 papers), with the
  same output: the text object of a character is asked for only where it
  is needed, a line without special characters is not searched for them,
  and headings and running headers are worked out once per line.
  (December 2026)
- PDF tables, from background colours, rules and repeated headings, each
  tried on its own against the XML of the same papers (December 2026):
  - a header on a coloured band ends where the colour ends, and the edges
    of coloured row stripes part the rows;
  - in a table with a rule for each row, the lines between two rules are
    one row; a label beside several rows (rules that leave out the first
    column) is one cell over them;
  - a heading stands over several columns when the headings under it
    repeat ("n | %" under "Men" and under "Women");
  - tagged PDFs: headings no longer lie over each other, and the row under
    a heading over several columns is a header row too;
  - a table on a page turned sideways is found when its caption is the last
    line of the file ("Table 1 (Continued)"), and a caption without a table
    takes the one table without a caption on its page;
  - boxes with a statement or an abstract, and rules around text in two
    letter sizes, are no longer read as tables.
- `pdf_reading.captionless_tables` and `pdf_reading.heading_numbers` are
  on by default; a profile can set them to false. They were left out
  before because they changed nothing on the check sets; with the present
  reader both bring the text closer to the XML. (December 2026)
- PDF headings and parts (December 2026):
  - the font, size and capitals of the paper's own headings tell a
    top-level heading from a subheading, and a heading over two lines is
    joined;
  - numbered run-in headings ("2.1. Data analysis. We ..."), part names
    with a number out of order or a Roman number, and more names of the
    supplement are found;
  - an abstract set in its own letters is read as one block, also beside
    the introduction;
  - notes in small print at the foot of the first two pages (funding,
    conflicts of interest) are back matter; the text goes on after them;
  - long figure legends in small print are read whole, also over a column
    or a page after the reference list;
  - running heads with the page number on the left of even pages and on the
    right of odd ones are removed; before, many stayed in the text;
  - text of fonts without Unicode values is read from the glyph numbers
    when they are in the standard order.
- XML: a formula in TeX is read without its TeX code, and the text of a
  paper before its first section is the introduction. (December 2026)
- PDF tables found by letter size (December 2026):
  - a table that goes on over the next pages without a caption there is
    read as "Table N (continued)" when it is set smaller than the running
    text, also without rules. Before, its rows stayed in the running text;
  - rows below a caption that the file gives in another place are read as
    the rows of that table.
- PDF back matter (December 2026):
  - "Open access" printed over the title starts no back matter in papers
    of any length (Frontiers; before, the editors, the title and a
    structured abstract could follow it there);
  - "Publisher's Note" and "Disclaimer/Publisher's Note" after the
    reference list are back matter, not references;
  - "Supplementary Materials: ..." (MDPI) is split off as a heading;
  - statements in small print in the first half of a paper (PLOS, page 2;
    notes on page 1) are back matter, and the running text goes on after
    them.
- evaluation/structure_vs_xml.py: a repeated phrase ("reviewed and edited
  the manuscript") is compared with every place it has in the other text,
  not only the first. Before, its second place counted as an error, so
  part_agreement and the recall and precision of the parts were too low.
  (December 2026)
- Map: `item_accuracy.csv` is written only with `--accuracy` (before, it
  was written empty without it). With `--reference`, the last line names
  `rates_ppi.csv` as the rates to report, a message counts the rows left
  empty for too few judged papers, and the note says how many strata have
  too few (strata without a paper read are not counted). (December 2026)
- `methodtrace workbook OUT.xlsx --from-batch RESULTS --sample N`: draws
  the papers to judge at random from those a batch run could read, for
  `map --reference`; with `--strata COLUMN`, N from each value. The
  papers come in random order, the same `--seed` gives the same papers
  and a larger N keeps them. The design is written in the workbook, and
  the list with each paper's `sample_prob` in OUT_sample.csv.
  (December 2026)
- `methodtrace compare --papers`: hits files of papers of the run that are
  not in the workbook are left out, so the whole `hits/` folder can be
  given for a sample (before, it stopped). (December 2026)
- docs/statistics.md and README: why PPI++ and DSL, and when Rogan-Gladen;
  a table of interval widths by the number of judged papers. In
  docs/statistics.md PPI++ and DSL now come before Rogan-Gladen (Sections
  3 to 5 renumbered). (December 2026)
- PDF tables, tried one at a time against the XML of the same papers
  (December 2026):
  - a caption of several lines in the size of the running text is read
    whole (tables and figures; before, its second line ended the table);
  - a table above its caption is read when there is none below it
    (Scientific Reports), and rows that a file gives after the caption of
    another table go to their own;
  - a back-matter heading ("Funding") in small type ends a table, so the
    statements after it are read;
  - a heading over several columns heads all of them: from the ColSpan of
    a tagged PDF, or from the short rule under it; a rule over all
    columns but the first no longer ends the header;
  - text that pdfium gives as one line although it is not is cut: a table
    on a page turned sideways, and the last line of a column that runs on
    into a caption after a line-end hyphen;
  - a sideways table is not ended by long cells that look like running
    text, and a word on a sideways page is no heading;
  - more captions are found: "Table 1 - ...", a title in quotes or
    starting with a small letter or a number, "Table." without a number,
    "Extended Data Table 2"; a description in the size of the running
    text under a caption belongs to it;
  - a table without a caption that continues one takes its cells from the
    tags of a tagged PDF too;
  - soft hyphens and zero-width spaces are left out of cells and
    captions, and a word broken at a line end in a tagged cell is joined.
- Tables (XML and PDF): a row without a first-column cell takes the row
  label of the row above it (`tables.csv`, `table_text: cells`).
- PDF: an abstract without a heading and without labels is found on page 1
  when keywords, the introduction or a heading numbered 1 follow it, or
  when it is set in another letter size than the running text (Nature
  journals, ACS, MDPI, Hindawi and others). There, a change of the letter
  size also parts the title and the authors from the abstract. (December
  2026)
- PDF tables: the notes under a table are no longer read as its rows. They
  are the last lines under the rule that closes the table, or in smaller
  letters, or, in a tagged PDF, without a tag of the table; such a table
  now keeps its tagged cells. (December 2026)
- PDF tables: words of a cell of a tagged table are no longer joined when
  the space between them has no tag. (December 2026)
- PDF: an abstract that went on into the paper, because the headings after
  it have names the rules do not know, ends at the first heading after its
  keywords, or at the last heading before the third page it reaches; the
  text after it is part "other". (December 2026)
- `batch --jobs N` reads N papers at a time, each in its own process. The
  output files are the same as without it. (December 2026)
- Reading PDFs is faster: the characters of a page are asked from pdfium
  once and shared by the readers, and a rule's own pattern is tried before
  its other conditions. The output is unchanged.
- README: claims toned down to what has been shown. The transparency
  profile was tuned on PubMed Central papers, not on papers of any field;
  the speed is half a second to a second per PDF (it said under half a
  second); the
  comparison with LLMs says that none has been made; corrections need a
  person's judged sample, and their limits are named.
- The profiles for qualitative evidence syntheses (`thematic_synthesis`,
  `cerqual`) are on hold: their items need the view of qualitative
  methodologists before an evaluation makes sense. They stay in the
  package unchanged; the documentation says so and uses the default
  profile in its examples. (Decided in December 2026.)
- Map: the accuracy tiers (`auto`, `map`, `person`, `not_estimable`) are
  gone. Their cut-offs decided which items got a corrected rate; rates
  corrected with a judged random sample (PPI++) do not need them, and
  choosing items on the sample that also measures Se and Sp biases the
  Rogan-Gladen rates. Se, Sp and PPV are now given for every item with
  95% intervals. `person_decides` stays as a mark of the item
  definition. (Decided in December 2026.)
- `methodtrace map`: PPI++ is the usual way and Rogan-Gladen an option.
  - `--reference` (reference values of a random sample of the mapped
    papers) now gives `rates_ppi.csv` by itself; `--ppi` is removed.
  - `--accuracy` corrects every item with Se + Sp above 1, with no
    tier, and `person_decides` items too (named in the note).
  - New `--known` (with `--accuracy`): papers counted by their known
    value, such as tuning papers. This is what `--reference` did with
    `--accuracy` before: **change `--reference` to `--known` in such
    commands**, since tuning papers must not be used for PPI++.
  - New `differences_ppi.csv` (`--reference` with `--by`): each group's
    PPI++ rate minus the first group's, with a 95% interval; each group
    is corrected by its own judged papers, so the tool's error may
    differ between the groups (docs/statistics.md).
  - `--strata`: one lambda for all strata and one small-sample term for
    the whole judged sample. Before, each stratum had its own of both, so
    the term grew with the number of strata: intervals are now about a
    third narrower on average with 10 to 15 strata, in simulations that
    keep the 95% coverage (docs/statistics.md). Rates with `--strata`
    change a little; without it nothing changes. `lambda` is now filled
    in with strata too.
  - New `cooccurrence_ppi.csv` (`--reference`; `cooccurrence_by_ppi.csv`
    with `--cooccurrence-by`) and two heat maps: the PPI++ share of papers
    with both items of a pair, the conditional shares and phi, with 95%
    intervals. It does not assume that the tool's errors on the two items
    are independent.
- Output files: `item_tiers.csv` is now `item_accuracy.csv` (Se, Sp and
  PPV with intervals); the columns `tier`, `tier_a` and `tier_b` are gone
  from `paper_items.csv`, `rates.csv`, `rates_ppi.csv`,
  `differences.csv` and `cooccurrence.csv`; `reference_papers` in
  `rates.csv` is now `known_papers`. The export JSON is `schema_version`
  3 (`se`, `sp`, `ppv` in place of `tier`); the viewer still reads 1 and
  2. The warning for an accuracy file with fewer than 80 papers is gone
  with the tiers it was for.
- PDF parts: "Abstract" on page 1 starts the abstract also when the
  PDF gives the introduction first; a structured abstract without a
  heading ("BACKGROUND: ... METHODS: ...") is no longer read as the
  introduction; the keywords end at the next heading or at the first
  full sentence after them (whole introductions, mostly of SAGE and
  Wiley papers, were part "keywords" and not searched). Median part
  agreement of PDF and XML on the development sample: 0.90 to 0.91
  (docs/pdf_vs_xml.md).
- PDF statements: a statement inside the acknowledgments ("Data, code,
  and materials availability: ...", Science journals) gets a section of
  its own, so rules for availability sections find it. More names of
  statements: "Data and resource availability", "Grant information",
  "Footnotes and Disclosures" and others (XML too). Wiley headings with
  broken words ("DATA AVA I L A B I L I T Y") are read.
- PDF: the ligatures fi, fl and ft in Royal Society of Chemistry PDFs
  are read ("significant", "after", "conflicts of interest").
- XML parts: a section title with a number or a stop written into it
  ("3. Results", "Methods:") and no sec-type starts its part; before, it
  was part "other", or Methods after the Discussion stayed in the
  Discussion. On the development sample the median part agreement
  of PDF and XML went from 0.88 to 0.90, the Results precision from 0.75
  to 0.81 (docs/pdf_vs_xml.md).
- PDF tables: a whole number alone on its line inside the page is a cell
  of its table; before, it was taken for a page number and lost. A
  caption's label alone on its line ("FIGURE 1") on several pages is no
  longer taken for a running header, so these captions and their text
  leave the running text.
- Values: "1,234" is read as 1234 (it was 1). With `decimal_comma`,
  "0,123" is read as 0.123 (it was 0). The unit of a value is no longer
  "%" only because of the level of its interval ("0.75 (95% CI
  0.60-0.90)").
- Supplements: the no-break hyphen of Word is read ("GRADE-CERQual" was
  "GRADECERQual"), and text files saved as UTF-16 with a byte-order mark.
- Fixes: a tagged PDF table whose cell says it spans endless columns no
  longer fills the memory or stops the run (at most 1000, as for XML); a
  statement printed after the reference list no longer goes back to the
  Methods on the next page when a note ("Ethics approval") came before
  the list; a byte-order mark at the start of a text supplement is not
  read as text; `methodtrace map --by` takes a row of the papers file
  with fewer cells than the header as "(empty)" (it stopped with an
  error). Corpus scripts: a broken XML file no longer stops
  `make_fulltext_screening.py`, and `sample_openalex.py` tries again
  when the connection is lost while an answer is read.
- PDF: signs that two symbol fonts (AdvP4C4E74, TeX_CM_Maths_Symbols)
  give the names of other characters are read as printed: "P = 0.02",
  "CD3+", "the 5′ end", "(n)" and arrows were read as "P ¼ 0.02",
  "CD3þ", "the 50 end", "ðnÞ" and "!". The letters ð and þ in names
  are in other fonts and stay.
- PDF parts: "References" starts the reference list also in the first
  half of a PDF when the paper's text is over (author manuscripts with
  the figures and tables after the list); before, the list, tables and
  figures were read as back matter. New titles of the list: "References
  and notes", "References:", "Reference" over an entry. "STAR Methods"
  and "Method details" (Cell Press) are Methods headings, in PDF and
  XML. On the development sample the back-matter precision against the
  XML went from 0.33 to 0.49, the Methods recall from 0.84 to 0.87
  (docs/pdf_vs_xml.md).
- PDF parts: a reference list without a heading we know (Wiley prints
  none; "Referencias"; "■ REFERENCES") starts at its first numbered
  entry; before, the list was read as back matter or as the last part of
  the text. "Open access" over the title of a paper of up to three pages
  no longer makes the whole paper back matter. On the development sample
  the back-matter precision against the XML went from 0.49 to 0.52, the
  median part agreement from 0.87 to 0.88 (docs/pdf_vs_xml.md).
- PDF: minus, plus-minus, comparison, multiplication and degree signs,
  asterisks and bullets that a common publisher symbol font
  (AdvP4C4E74) sets without a Unicode value are read from their glyph
  names: "-0.67" was read as "0.67". New dependency for PDFs: pypdf
  (BSD licence, pure Python), which reads the names; it opens a PDF
  only when a page has such a character. On the development sample the
  minus signs lost in table cells went from 17% to 1%, plus-minus signs
  from 10% to none but one (docs/pdf_vs_xml.md).
- PDF tables: rows that are not spaced apart are split at their lines of
  values (numbers in two or more columns); before, a header set wider
  apart could join the rows of a whole table. A rule under the table is
  no longer taken for the rule under its header (the whole table became
  header). A tall symbol from another font no longer moves its cell off
  its line. On the development sample the share of XML body cells found
  in the PDF tables went from 74% to 86%, with the heading and row label
  from 44% to 49% (docs/pdf_vs_xml.md).
- papers.csv: new column `qc_lost_signs`, the signs before numbers that
  a PDF's font does not name (a minus read as nothing). Five or more are
  a QC reason ("signs not read") for profiles that read table cells.
- `evaluation/tables_vs_xml.py` also counts the signs lost in the cells
  found (the comparison itself leaves out signs).
- docs/pdf_vs_xml.md: the tables part is computed again.
- `map --ppi`: the variance of the PPI++ interval always includes a
  small-sample term, 2/n^2 for n judged papers. It replaces the floor of
  1/n^2 (no disagreement between tool and reference) and the Wilson
  interval (every judged paper with the same reference value), which
  left the interval too narrow when the judged sample had one to a few
  disagreements and the corpus was large. Rates do not change; intervals
  are wider, `gain` is always given, and the notes about these cases and
  about few judged papers with the item are gone. The same term is in
  the judged sample's own interval and in each stratum (`--strata`).
- `evaluation/ppi_coverage.py --corpus N` plays out a large corpus;
  docs/ppi_coverage.md is computed again with it and with the new term.
- docs/statistics.md: corrected (a raw rate estimates how often the tool
  finds an item, not how often it is reported; the margins of the
  corrected co-occurrence equal rates.csv only without `--reference`; no
  corrected Jaccard index is written; what clipping lambda does; what
  sharing Se and Sp cancels in group differences), and assumptions added
  (independent papers, tier and correction from one sample, stratum
  weights taken as known).
- docs/pdf_vs_xml.md: how the PDF reader agrees with the XML of the
  same papers on the transparency development sample (text, parts,
  headings, table cells, transparency items), with its caveats
  (optimistic, agreement rather than accuracy).
- PDF tables: a caption whose lines' boxes overlap a little goes on
  over its next lines (before, its title became the table's first
  header row), and a line with gaps as wide as a table's ends the
  caption (the first header row is no longer read as caption text).
- `evaluation/structure_vs_xml.py`: headings_found leaves out the
  XML's caption labels ("Figure 1") and structured-abstract labels,
  which the PDF reader reads as part of a caption or a sentence, as
  they should be; before, they made most of the headings counted as
  not found. xml_headings still counts all XML headings.
- PDF: more names of the competing-interests and funding headings
  start the back matter ("Declaration of competing interest",
  "Disclosure statement", "Funding/Support" and others), and a
  statement after the reference list ("Competing interests: none")
  is back matter, no longer part of the references.
- QC: two new reasons to check a PDF by hand, "not in English?" (few
  common English words) and "garbled text (letters shifted)" (text
  whose letters are moved a few places by a broken font, which gives
  no odd character), with the columns qc_english_words and
  qc_shifted_words.
- Sentences (PDF and XML): a period inside square brackets no longer
  ends a sentence ("[A review of 17 cases. Author's transl]"); one
  capital letter after a word in lower case ends a sentence when a
  word that starts sentences follows ("in group A. The others").
- PDF reading: captions
  numbered with Roman numerals or an e ("Table IV", "Table e1",
  "eTable 2") are found; a numbered line matches the PDF's outline
  with or without its number; in a tagged PDF, long table cells that
  look like running text stay in the table. No cell of the bundled
  profiles changed on the check sets.
- PDF links (`pdf_reading.link_citations`): in a numbered list whose
  destination names carry other numbers than the entries, the entries
  at the destinations' points are tried (with the same agreement
  check).
- XY-cut reading order: the top band of a page goes first and the
  bottom band last, by their place on the page (a footer that pdfium
  lists first no longer starts the page).
- QC: a scanned page stored as several picture strips counts as a
  picture page.
- tables_vs_xml.py matches tables numbered "Table e1" or in Roman
  numerals.
- Code: the rules of a page are read once for its tables; the section
  before a table row read as a heading is kept as the loop goes.
- PDF tables: the pieces of a cell are joined line by line, left to
  right (a raised capital or superscript no longer puts the right piece
  first); one bold header row of two lines stays one header row; a
  short last line ends the table note above it; column gaps are
  measured from the exact edges of the pieces; and tables without a
  caption read bold header rows too (the text page was not passed on).
  No cell of the bundled profiles changed on the check sets.
- PDF tables: in a tagged PDF, a captioned table's cells come from its
  structure tree (Table, TR, TH, TD), with columns placed again by
  position; columns are found without group rows of one wide piece;
  leading bold rows are the header when no rule ends it; and the part
  of a table continued at the top of the next page is read as
  "Table N (continued)" without `captionless_tables`. tables.csv and
  `table_text: cells` change; no cell of the bundled profiles changed
  on the development PDFs or the check sets except three in one
  unscreened paper (table text that had been read as Methods).
- PDF reader: in a tagged PDF, a line marked as an artifact (running
  heads, footers, "Author manuscript" banners) that lies outside the
  running text is left out; marked lines inside the running text are
  kept, and a PDF with more than a quarter of its text marked is read
  without the marks. No cell changed on the development PDFs or the
  check sets.
- PDF reader: soft hyphens, zero-width spaces and the hyphen U+2010 are
  tidied before lines are joined, so words broken at such a hyphen are
  joined as words broken at "-".
- `evaluation/structure_vs_xml.py` also gives the back-matter recall
  and precision.
- `compare --pair-errors --strict`: the independence check for the
  columns that `map --strict` corrects (tool items in strict mode: use
  stated for the tool's rows and for a reference yes). `pairs.csv` has a
  `mode` column.
- README: a shorter opening and a Design section (what the tool reads,
  what is left to people, why rules, how errors are corrected).
- PDF reader (three small fixes; no output changed on the PDF check
  sets or the transparency development PDFs): a back-matter title in
  its own font is split off only where the font changes at a space
  ("**Funding**Agency" is one word); a small line with a link is kept
  as a statement when it says "funding" or "grants"; the Cochrane
  abstract label "Authors' conclusions" is also found with a curly
  apostrophe.
- Docs brought up to date (review of December 2026): the items whose
  supplement hits count (now also the CERQual levels and tables); the
  parts read by default and with `--accuracy`; author-year PDFs with
  `link_citations`; the profiles that count tables; the supplement
  file types; the Zenodo / figshare DOI limit; `make_split --items` in
  docs/corpus.md; `results.csv` columns in the example; the test list;
  the rule-book check; a README link that broke on PyPI.
- GRADE-CERQual profile (draft): the 2018 series cited by first author
  and year also counts with one or two co-authors before "et al."
  ("Lewin, Bohren, et al., 2018"), still only when the reference list
  has the work.
- Thematic synthesis profile: the item "Stage 2 in the original words"
  (`stage_2_term`) also counts "descriptive and analytical themes" and
  the word in quotes ("'descriptive' themes"), as the Stage 2 item did
  already; the items file says so.
- New docs/statistics.md: the formulas of the raw, corrected, combined
  and PPI++ rates, the co-occurrence correction, the DSL input and the
  checks of compare.py, with the adjustments made for small samples and
  the assumptions behind each; linked from the README,
  docs/architecture/outputs.md, docs/ppi_coverage.md and CLAUDE.md.
- GRADE-CERQual profile (draft): the concern and confidence levels count
  in supplementary files (an Evidence Profile given as a file), as the
  two tables do; their items had `supplements: true` but no
  `supplement_pattern`, so no supplement hit could count. The
  consistency test now checks that every item with `supplements: true`
  has an entry with a `supplement_pattern`.
- Review of December 2026 (software; no rule changed, check-set output
  unchanged):
  - `corpus/make_split.py --workbook` made a workbook with the
    transparency items after the default changed; it now uses the
    thematic synthesis items (`--items` for another).
  - `map --dsl`: a stratum, or a table, with no judged paper is refused
    (its `sample_prob` would be 0); `--strata` with `--sample-prob` or
    `--sample-prob-column` is refused (both set `sample_prob`);
    `--sample-prob-column` is checked only on the papers read; new
    column `COLUMN_sample_prob` per item (`sample_prob` times the share
    of judged papers with a yes / no for it), for items some judged
    papers have as unclear or n/a.
  - `map --ppi --strata`: the strata's rates are weighted before they
    are kept within 0 and 1; a stratum whose papers were all unread is
    left out instead of giving no rate; the note on few judged papers
    with the item looks at each stratum.
  - `rates.csv` with `--reference`: a judged paper the batch could not
    read is no longer counted by its reference value (`reference_papers`
    could exceed `papers`).
  - `compare`: `--groups` and `--papers` link an id exactly first, as
    the hits files are ("sub-paper-1" no longer stands for "paper-1").
  - The batch summary, the viewer and two error messages no longer
    speak of the Methods only for profiles that read the whole paper.
  - An entry's `parts` no longer keeps its rows out of supplementary
    files (as for the item's parts), and rows by citation follow the
    entry's `sections`, `not_sections`, `parts` and `not_parts`, as rows
    by name do. No bundled profile uses these together, so no output
    changed.
  - `workbook` / `upgrade-workbook` with an unknown items name list the
    bundled ones; a recorded items file not found says it came from
    papers.csv; `export` looks for the viewer in the installed folder
    first.
- Map, PPI and DSL (December 2026): `map --strata COLUMN` (with
  `--ppi` or `--dsl`) for a judged sample drawn within groups (for
  example the same number of papers per year): PPI++ is estimated in
  each group and the groups are weighted by their size; DSL gets each
  group's judged share as `sample_prob`. Without it a simple random
  sample is assumed and a note says so. The DSL input now leaves out the
  papers the batch could not read, as the other estimates do, and has a
  `COLUMN_labelled` flag per item (1 only when the reference gives yes or
  no); `rates_ppi.csv` has `judged_no_value` (judged papers whose
  reference is unclear or n/a, counted as not judged) and `strata`.
  The README says which of the four estimates to use when.
- `compare --pair-errors` also checks the papers the tool finds both
  items in (`tool_both`, `tool_both_expected`, `p_two_sided`), since
  errors that avoid each other bias the corrected co-occurrence as much
  as errors that fall together, and pooled they can cancel.
- `compare --by COLUMN --groups CSV --group-results OUT.csv`: Se and Sp
  of each item per group (such as year), with the difference from the
  first group and Newcombe's interval, flagged at 0.10 or more when the
  interval leaves out 0; a check of the shared Se and Sp that the
  corrected rates and `differences.csv` assume.
- The PPI variance floor (one disagreement in n) is kept after a
  simulation of other floors; the architecture notes say why.
- Transparency, data shared: a DOI of a data repository (Dryad,
  Zenodo, figshare, ...) given without data words is no longer counted
  when the sentence names code and no data ("Scripts are available at
  https://doi.org/10.5281/zenodo...."), or in a section on code alone
  ("Code availability"). The DOI rule is now an entry of its own with
  the same name. Profile 0.3.0.dev0.
- Matcher: a tool that its own `sections` or `not_sections` rules out
  is not counted as another tool named in the sentence (as already for
  `unless`, `parts` and `near`); one function, `entry_applies`, decides
  both. No bundled profile sets these options on tools, so no output
  changed.
- Code: the common heading names moved to `src/section_names.py`, so
  pdf_layout no longer imports pdf_text (an import cycle); the PDF
  readers use `with opened(path) as doc:`; the pattern cache is bounded
  (4096 patterns); two unused imports removed. No output changed.
- The default profile is now `transparency`: a command that needs
  an items file and is given none (`export`, `map`, `workbook`,
  `compare`, `upgrade-workbook`, `rulebook` without a profile) uses
  `annotation/items_transparency.yaml`. `thematic_synthesis` is one of
  the bundled profiles; its items file is renamed
  `annotation/items_ts.yaml` (was `annotation/items.yaml`; bundled
  name `items_ts`, was `items`), and the profile's `items` key names
  it, so `batch` and `rulebook` find it as before. For thematic
  synthesis output, give `--items items_ts` to `export`, `map`,
  `workbook`, `compare` and `upgrade-workbook` (December 2026).
  `evaluation/run_sets.py` defaults to the transparency profile and
  gives compare the items file the sets file's profile names. Code
  version 0.3.0.dev0; no rule changed.
- `batch` records the items file it used in papers.csv (new column
  `items_file`: the bundled name, e.g. `items_ts`, or the path given).
  Without `--items`, `export`, `map` (the papers.csv next to the table)
  and `compare` (with `--papers`) use the recorded file, so a thematic
  synthesis run is not read with the default profile's items by
  mistake; a given `--items` other than the recorded one gets a
  warning. Runs made before have no record and get the default.
- The thematic synthesis rule book is now `docs/rulebook_ts.md` (was
  `docs/rulebook.md`), named like the other profiles' rule books.
- New draft profile `cerqual` (GRADE-CERQual reporting, December
  2026), items in `annotation/items_cerqual.yaml`, rule book
  `docs/rulebook_cerqual.md`: 23 items on how a qualitative evidence
  synthesis reports its GRADE-CERQual assessments, mostly in the exact
  words of the guidance, after the reporting questions of Wainwright et
  al. 2023. Profile and items 0.1.0.dev0. Not evaluated.
- Rule book: a profile with no negation (`negation_pattern: '(?!)'`)
  says "none in this profile" for each entry, not that a negation
  leaves the row out.
- Thematic synthesis: three new items count the stages in Thomas &
  Harden's own words (group `stage_terms`, dimension `stage_terms`):
  `stage_1_term` ("line-by-line coding", hyphens or spaces, or "coded
  line by line" with nothing between), `stage_2_term` ("descriptive
  theme(s)") and `stage_3_term` ("analytical theme(s)", not "analytic").
  A strict count beside the broad stage items, which are unchanged.
  Profile and items 0.3.0.dev0. The example papers' reference values
  include the new items.
- PPI rates: when every judged paper has the same reference value, the
  tool agrees with all of them and some papers are not judged, the
  `gain` column of rates_ppi.csv is empty, as for any other one-valued
  sample (both intervals are the sample's Wilson interval). Before, the
  variance floor made it 0.0000.

Otherwise documentation and rule-book wording only; no rule changed and
no hit or judgement changed.

- README: install from PyPI first (`pipx install methodtrace`, with
  the `annotation` extra for the workbook commands); a table of the
  three profiles (items file, status, parts read, rule book) and of
  the four ways to get a rate (raw, Rogan-Gladen, PPI++, DSL input); a
  warning that `export`, `map`, `workbook`, `compare` and
  `upgrade-workbook` use the thematic synthesis items unless given
  `--items`; the commands written as `methodtrace` commands
  throughout; the map's full list of output files; `differences.csv`
  needs `--accuracy` and `--by`, `--dsl` needs `--reference`; the
  thematic synthesis profile named where "the bundled profile" was
  ambiguous (the target trial emulation profile does read cited
  tables); the tier cut-offs and the evaluation history given once;
  the 145 annotated papers explained (19 tuning, 26 and 100 evaluated).
  The corpus scripts moved to docs/corpus.md.
- examples/README.md: the export step to the viewer; the disagreements
  file described as it is (four rows). tests/test_examples.py runs the
  export step too.
- Rule books: alternatives listed under "Any of:" without a bare "-"
  line; "no cited figures or tables"; the TTE group "Data source"; the
  wording for profile entries no active item uses.
- docs/architecture: section headings in pdf.md and xml.md; matching.md
  rewritten by topic; corrections: several matches in one sentence
  (merge_uses), `same_clause:after_generic` (one clause only), the
  conditions of captionless tables (two rules at 30% of the text
  width, a double rule within 4 points, any first line starting
  "Table N" as the label), the reading time of PDF links (the PDF is
  opened once), the PDF outline (it finds a heading but does not
  change the part), supplements (PRISMA and ENTREQ), where the tier
  constants are (accuracy.py), the viewer's escaping of "<", and the
  packaged viewer and `items` command. The month and review of each
  change were removed from these docs (they are kept here).
- Comments: profile YAML comments without revision history (versions
  unchanged); the workbook's outside_methods text.
- `src/version.py` 0.2.2.dev0 (the rule-book output and the PPI `gain`
  column changed).

## 0.2.1 - 2026-12-20

The first release of the 0.2 series: 0.2.0 was prepared but not
published, and its changes (below) are part of this release.

- PPI rates: when no judged paper has the tool and the reference
  disagreeing, the variance of the correction term is at least 1/n^2,
  the variance of one disagreement among n judged papers (decision by
  the user, December 2026, after a review found such intervals too
  narrow: coverage 0.89-0.90 for coi at n = 50 and code at n = 100 in
  the coverage simulation, now 0.96-0.98). `make_map` notes it.
  docs/ppi_coverage.md: tables rerun, and why the PPI++ rate has a
  small bias at small n.
- Profiles: an entry's `parts` or `not_parts` given as an empty list is
  refused (it silently meant every part). An entry outside its parts is
  no longer counted as another tool named in the sentence. The docs and
  code comments now say that the part "unknown" must be listed to be
  kept. No output changed on the check sets or the development sample.
- XML reading: back matter, `<notes>` and footnotes with an empty
  `<title/>` are read under the name of their statement type
  ("Data availability"), as those without a title; before, their
  section was empty. No output changed on the development sample.
- `evaluation/structure_vs_xml.py` does not stop at a PDF with damaged
  metadata; `annotation/compare.py` resolves the items file once.

## 0.2.0 - 2026-12-20 (not published; released as 0.2.1)

- Documentation: the docs, rule books, profiles and items files describe
  each rule as it is, without saying who decided or asked for it; that
  history is kept in this changelog only (CLAUDE.md says so).
- PPI rates: when every judged paper has the same reference value, the
  interval is the sample's Wilson interval instead of a normal interval
  of no width, and a group with fewer than five judged papers with (or
  without) the item is noted (a coverage simulation found the
  zero-width intervals missed the rate of rare items).
- `evaluation/ppi_coverage.py`: coverage and width of the PPI++ interval
  on a fully judged sample, from many random draws of n judged papers.
- docs/ppi_coverage.md: the coverage simulation on the transparency
  profile's development sample (XML and PDF), with the warning that its
  numbers are optimistic (published by decision of the user).
- PDF reading: a back-matter heading without a stop, in its own font
  ("Funding This study was funded ...", Springer), is split off its
  line, and a run-in back-matter heading in the second half of the
  paper starts the back matter. "Data availability", "code
  availability", "data sharing" and "open access" are back-matter
  titles. On the check sets one cell changed (an author-contributions
  note is now back matter).
- Transparency profile: its development and evaluation samples are
  English-language papers only, by the language the article declares
  (decision by the user, December 2026; `docs/architecture/scope.md`).
- Review 10 fixes: PPI rates and their intervals stay within 0 and 1
  (a clamped estimate is noted) and one unjudged paper still adds the
  tool's variance; dsl_input.csv no longer repeats a --papers column
  named like its own; `--sample-prob` with `--sample-prob-column` and
  a missing or wrong probability are refused; a wrong `--items` name
  gives a message, not a traceback (make_map, export_json, annotation
  scripts). PDF reading: a run-in heading must differ in style from
  the running text and may be followed by "(1)"; the labels of BMJ /
  JAMA / Lancet / Cochrane abstracts no longer end the abstract; a
  run-in heading after a back-matter box returns to its part; a small
  data or code statement with a link below the text is no longer
  dropped as a page note. structure_vs_xml.py survives a damaged PDF
  and refuses --by with --pdf-group; fetch_aws.py skips a key named
  "."; publish.yml passes event values through env, refuses GitHub
  pre-releases and also installs the source archive. No cell or row
  changed on the check sets.
- Profile entries take `parts` and `not_parts` (lists of part names,
  checked when the profile is loaded); the rule book shows them. New
  command `methodtrace items` lists the bundled items files.
- Transparency profile, review 10: "Funded by" no longer counts in the
  introduction or discussion, and a new "Study funded by" entry
  counts "This work was supported by" anywhere; "received a grant
  from"; single-word Funding section titles (Grants, Sponsorship,
  Support); code that "was used" still counts when it is the authors'
  own; more code wording (workflow, replication package, downloaded,
  posted); data "can be downloaded from" a repository, "Source data
  are provided with this paper", "We deposited the data in ...", "cannot
  be publicly shared"; a data availability section no longer counts
  "made available by the authors, without undue reservation",
  restricted access, code sentences or data that "come from" others.
- XML reading: footnotes and notes without a title are read under the
  name of their statement type ("Competing interests", "Funding",
  "Data availability") instead of "fn-group" or the raw fn-type, and a
  custom-meta statement of two words ("None declared.") is read. The
  transparency Funding section entry skips a line that is only its
  heading ("Financial support"). No cell or row changed on the check
  sets.
- New draft profile `transparency` (`config/profiles/transparency.yaml`,
  `annotation/items_transparency.yaml`, `docs/rulebook_transparency.md`):
  competing interests, funding, registration, data sharing, code
  sharing and reporting guideline, read in the whole paper. Not
  evaluated. The target trial emulation profile is on hold.
- XML reading: statements in the front matter are read as back matter:
  all `<author-notes>` footnotes, the `<funding-group>` (section
  "Funding"), a `<custom-meta>` statement (PLOS "Data Availability",
  read once when the front notes repeat it) and `<notes>` in `<front>`.
  A funder's `<institution-id>` is no longer text, and an award group's
  funder and award id get a space between them. No cell or row changed
  on the check sets.
- Transparency profile, more wording (December 2026): a flow diagram
  named after a guideline counts, figure captions are read for the
  reporting guideline, guideline names written in full, funding thanked
  for in the acknowledgements, a repository address next to "on
  request" still counts as shared. English only (decisions by the user).
- XML reading: a `<funding-group>` inside `<support-group>` (JATS 1.3)
  is read. Sentence splitting: "U.S." and "U.K." do not end a sentence.
  No cell or row changed on the check sets.
- Profile entries take `sections` (only in sections whose title
  matches, not on the heading line) and `not_sections` (never in such
  sections); the rule book shows both.
- Publishing: `.github/workflows/publish.yml` puts each GitHub release
  on PyPI as `methodtrace` by trusted publishing (a manual run goes to
  TestPyPI). pyproject.toml gains the project links; the README links
  are full GitHub addresses, so they work on the PyPI page.
- make_map: `--ppi` writes rates_ppi.csv, each item's rate by
  prediction-powered inference (PPI++) from the tool and the judged
  papers of `--reference`, which must be a random sample of the papers
  mapped; no Se / Sp from another sample is assumed. `--dsl` writes
  dsl_input.csv (one row per paper: reference and tool values,
  labelled, sample_prob) for regressions with design-based supervised
  learning. New module `src/ppi.py`.
- PDF reading (each tried on its own on the stress test and the check
  sets; no cell changed on the check sets):
  - A run-in heading in another font than the text after it ("Data
    sources. We searched ...") is split off its line. It sets the
    section only, so a structured abstract stays the abstract.
  - Small licence, copyright, DOI, link and date lines above or below
    the running text of a page are left out (reference entries kept).
  - A line-end hyphen is kept after re-, co-, pre-, de- before the same
    vowel ("re-engagement", "co-occurrence") and after intra-.
- structure_vs_xml.py: `--pdf-group PDF_FOLDER creator|producer`
  groups the summary by the program that made each PDF; the summary
  gives Methods and Results recall and precision pooled over words.
- Thematic synthesis profile word lists (each tried on its own on the
  check sets):
  - " and then " without a comma ends a clause for tool uses (one false
    "independent analysis" fewer in an annotated paper).
  - A purpose after a thing ("categories relevant to data synthesis")
    names no tool use (the extraction spreadsheet was taken for
    analysis).
  - Newer LLM names (GPT-5, GPT-4o, OpenAI o-series, Llama, DeepSeek,
    Mistral, Perplexity AI).
  - "NOS" alone counts as the Newcastle-Ottawa Scale only near words of
    appraisal (not "PDD-NOS").
  - "set aside" counts as inductive only with what was set aside
    ("assumptions", "questions"; not "articles were put aside").
- Rule fixes after code review 9, each tested on its own:
  - Negation: after a break with a comma, the text after runs on over
    a bare " and " to the next comma break ("Grey literature was not
    searched, and NVivo and EndNote were used" keeps NVivo).
  - PDF: the section interrupted by a box or note is restored when
    the body resumes on the next page; a note sentence that ends with
    a quote, bracket or citation after the full stop counts as
    finished; the check for a later body heading skips lines that do
    not start with a capital or number and stops at the references.
  - Values: the "=" of a ">=" or "<=" cut by the search window is no
    longer read as "=".
  - Target trial emulation (draft) word lists: code and data
    availability ignore negation ("data are not publicly available"
    is a statement of availability); the protocol table also counts
    "elements" and "emulation" tables and not baseline characteristics
    tables; availability headings with "and", "&" or "/"; matching
    leaves out predictive mean matching and "criteria matched";
    inverse probability weighting "of treatment and censoring"; R
    written as "R, version 4.3" or "R (4.3.1)"; the reporting guideline
    lookahead ignores case.
  No cell changed on the thematic synthesis check sets.
- Items files: each profile names its own (`items:` in the profile), and
  batch and rulebook use it when `--items` is not given, so
  `methodtrace batch target_trial_emulation ...` no longer uses the
  thematic synthesis items quietly. `--items` takes a file or a bundled
  name (`items_tte`), also when installed with pip or pipx; every
  `annotation/items*.yaml` is packaged. An items file whose matches are
  not in the profile is refused with a message.
- XML: entity declarations are now found by expat itself, so a comment
  with "]>" in the DOCTYPE or a UTF-16 file cannot hide one.
- Rule book: a single phrase written as a string is shown whole (it was
  split into letters); a profile without tools has no empty "Tools" or
  "Other use words" section; the TTE groups have titles
  (`group_titles` in the items file).
- evaluation/structure_vs_xml.py: part precision counts each PDF word
  once (it could exceed 1 when the XML repeats a passage), and
  sentence_f1 is empty, not 1.0, when no sentence end falls in matched
  text.
- make_map: a table without a paper_id column gets a clear error.
- Reference-standard workbook: without tool items, the two strict-count
  columns of the Summary sheet are left blank and narrow.
- corpus/fetch_aws.py and fetch_xml.py: only PMC ids name folders and
  files (other ids are skipped as bad_id / bad_pmcid); a lower-case id
  finds the file saved under the upper-case one; S3 folder keys are not
  written as files.
- Reference-standard workbook: the guidance that belongs to one method
  (scope, extra notes, example row) now comes from the items file
  (`annotation_guide`), and the tool and analysis-step columns are
  added only when the items file has such items. A workbook for
  `annotation/items_tte.yaml` has its own scope (the Methods and the
  tables they cite, such as the protocol table) and a note on the
  availability section. The thematic synthesis workbook is unchanged
  apart from one example. upgrade_workbook.py copies cells by column
  name.
- A second profile, target trial emulation (draft):
  `config/profiles/target_trial_emulation.yaml`, items in
  `annotation/items_tte.yaml` (19 items: the protocol table, eight
  protocol components, time zero alignment, a method for confounding,
  sensitivity analyses, data source, registration, code or data
  availability, reporting guideline, software), rule book
  `docs/rulebook_tte.md`. It reads tables cited from the Methods. The
  word lists were written on tuning papers and are not evaluated.
- Rule book: the general rules now say which floats a profile reads
  (`include_cited_floats`), instead of always saying tables are left
  out.
- tests/test_consistency.py checks each items file against its profile.
- PDF: a methods-like subheading inside a numbered section with another
  name ("3 | THE REVIEW", then "3.2 | Search methods") now starts the
  methods part, as in the XML reader. Before, the whole Methods of such
  a paper was "other" and not searched. Found by comparing PDF with XML
  reading on papers from other fields. On the check sets no cell or hit
  row changed.
- PDF: a back-matter note inside a body part ("Abbreviations" in a box
  beside the Methods) now also ends with its page. Before, in papers
  whose subheadings are run in, the rest of the Methods stayed back
  matter. Found by comparing PDF with XML reading on papers from other
  fields. On the check sets no cell or hit row changed.
- PDF: on a page turned sideways, a running header that pdfium joins
  to the table caption in one line is split off where the text turns,
  so the caption is found and the table is no longer read as running
  text (it often ended up in the Methods). Found by comparing PDF with
  XML reading on papers from other fields. On the check sets no cell
  changed; the context text of two unannotated papers lost a header or
  a side note.
- PDF: in a paper without an "Introduction" heading that has a Methods
  heading somewhere, the text before the first body part (title,
  authors, an abstract without a heading, the introduction) is now part
  introduction, not unknown, so it is no longer searched with the
  Methods. On the check sets one cell of an unannotated PDF changed (a
  hit in the introduction is gone) and one abstract row is gone.
- "Results and findings" (and "Findings and results") is a common
  heading name: it starts the results part in PDF and XML. Before, the
  whole Results of such a paper stayed in the Methods (PDF) or were
  "other" (XML). On the check sets no cell or hit row changed.
- PDF: a back-matter heading ("Ethics approval", "Abbreviations") inside
  the introduction, methods or results no longer ends the part for the
  rest of the paper: the next subheading of the paper's own goes back to
  the part before, if a later body part follows or the heading comes
  right after the part's own heading (Methods after the Discussion).
  Found by comparing PDF with XML reading on papers from other fields;
  on the check sets no cell or hit row changed.
- `evaluation/structure_vs_xml.py`: PDF reading against XML reading of
  the same papers without a profile or reference standard (running
  text, parts, sentence ends, headings), so any paper with both formats
  can be used to test PDF reading; summary by a column such as the
  publisher. Test in tests/test_evaluation.py.
- Remaining medium fixes from a code review:
  - PDF figure and table labels get their line-end hyphens resolved
    like captions (on the check sets one figure label lost a stray
    hyphen, "des-criptive"; no cell changed).
  - pdfium return values are checked: a character without a box takes
    the one before it, font names are read at full length (unknown
    when pdfium has none), and boxes are put in order. The XY-cut
    reading order stops instead of recursing when a cut leaves a part
    empty.
  - A match with `parts: null` has no part condition (it raised
    TypeError); one phrase may be given as text, and other non-lists
    are refused; `lookback_sentences` / `lookahead_sentences` must be
    whole numbers >= 0.
  - make_map: a difference whose group has no paper read says so in
    its note instead of "Se + Sp <= 1".
- Small fixes from a code review: XML table rows and keywords get the
  same hyphen normalising as the text (on the check sets only context
  texts changed: Unicode hyphens and minus signs in table rows
  became "-"); a table nested in a table cell is read once, as the
  cell's text; LibreOffice is given
  the supplement's full path and an output folder that exists; the
  supplements folder is listed once per batch, not once per paper; the
  rule book fences code with more backticks than the code holds and
  takes items without a group or a profile without dimensions; the phi
  heat map has no wide gap before its hatched-cell legend, and a pair
  read from a CSV with papers "0" is an empty cell.
- Rule fixes from a code review, each tested alone on the check sets
  with no change in output: `pattern_if_listed` and the reference-list
  check of `reference_pattern` follow the item's `case_sensitive` (they
  always ignored case; no bundled item has both); a tool named twice in
  a sentence whose row is a conflict keeps the uses of its other
  matches in `use_candidates`; in a table cell found by its heading or
  row label, a numbered citation ("[12] 75") is not the value.
- Values: the comparison sign before a number is found after any
  spaces or a numbered citation ("I2 >=   50%" was "=", "I2 < [12] 50%"
  had none); it was looked for in the 4 characters before the number
  only. No value row changed on the check sets.
- Negation: the text before a negation break reaches back to the last
  break kept, so a list break before a clause break no longer hides it
  ("titles and abstracts independently and excluded those that did not
  meet": the negation no longer reaches "independently"). On the check
  sets no cell changed and one row of an unannotated paper lost a false
  negation_suspected.
- Safety fixes from a code review, with no change in output on the
  check sets:
  - Phrases: a word skipped by `...` holds no hyphen or dash, so a run
    of hyphens no longer makes matching take exponential time
    ("well-known" now counts as two skipped words).
  - Supplements: a part of a docx / pptx / xlsx that unpacks to more
    than 200 MB is not read (zip bomb); PDF supplement pages are
    closed after reading.
  - XML: a file whose DOCTYPE declares entities is refused as not
    readable (nested entities); colspan is at most 1000.
  - `PdfDoc.close` closes its text pages and pages before the document.
  - `values.fmt` no longer fails on an infinite value.
  - Scripts run with `python -I` (run, batch, map, export, rulebook,
    cli, matcher, phrases) find their own modules.
  - batch: a file that cannot be read for its SHA-256 is an error of
    that paper, not of the run; tables.csv and values.csv are closed
    on any error.
  - make_map: a paper_id listed twice, or `--draws` below 1, is
    refused; a group value "nan" sorts as text.
  - Bundled profiles and items.yaml are looked for in the installed
    package first.
  - Corpus scripts: fetch_aws.py skips bucket file names that would
    land outside the article's folder; the screening workbooks store
    text that starts with "=" as text, not as a formula; the full-text
    pages escape the year and link.
  - Viewer: choosing the same file again reloads it; the download link
    of the checks is freed; a paper that could not be read is not
    called "No Methods part found".
  - Tests: test_cli imports the modules as a package without src/ on
    sys.path and checks that it lists every module; run_all shows a
    crashed test's traceback next to its failed checks.

- Long functions split into helpers, with no change in behaviour:
  `citations.citation_rows` (reference targets, tool mask, where a
  sentence cites an item, the row), `map_svg.heatmap_svg` (scale,
  cells, legend), `export_json.export` (values, rows, evidence,
  results) and `batch.batch` (output folder check, each paper's files,
  each paper's judgement). Output is unchanged on the check sets.
- Library functions (load_profile, resolve_profile, load_accuracy,
  find_papers, batch, make_map and others) raise `MethodTraceError`, a
  ValueError, for wrong input instead of ending the program
  (SystemExit), so code that calls them can catch it. The commands
  still print the same message and exit with status 1 (new
  `src/errors.py`).
- A PDF is opened once per paper (new `src/pdf_doc.py`): the layout,
  outline, links and QC text checks share its pages and lines, so the
  lines of each page are read once, not again for the links (with
  `link_citations`), and batch does not open the PDF again for the QC
  columns. Output is unchanged on the check sets.
- batch writes tables.csv and values.csv paper by paper, and reads each
  file's SHA-256 once. XML tables are turned into cells once (they
  were read twice with `table_text: cells`). The matcher tests the tool
  definition pattern once per sentence, not once per tool. Output is
  unchanged on the check sets.
- Checks: a value entry's `window: true` is refused; an item whose
  match has no dimension is refused; table columns are not built for
  absurd positions in a broken PDF (wider than 10000 points: one
  column). `cli.main` puts sys.argv back after a command.

- Numbered reference lists: one label the PDF or XML reader lost no
  longer drops every entry after it (the entry before keeps the lost
  one's text). On the check sets this completes several reference
  lists and changes a few citation rows and cells of unannotated
  papers; no annotated cell changed.
- Citations by number: a number glued to Table, Fig, Stage, Phase or
  Step is left out whatever the case ("TABLE1"); a sentence written
  twice (abstract and Methods) is told apart by the sentences around it
  when deciding whether it already has a row; an item listed twice
  reports the numbers of both entries. No change on the check sets.
- Tool uses: a tool ruled out in the sentence by its own unless or near
  no longer counts as "another tool in the sentence". The comments on
  default_use now say what it does: it decides before the steps named
  around the phrase (only context_prefers comes first). No change on
  the check sets.
- PDF link citations (`pdf_reading.link_citations`): an author in
  capitals agrees with the entry; a single R or B in a destination name
  counts only with no letter before it ("chapter3"); links to no page
  are left out. No change on the check PDFs.
- make_map: every CSV keeps its header when it has no rows (it was
  "empty"); cooccurrence_by.csv draws each group with its own seed (all
  groups had the same draws); a difference counts in its note the
  draws with no rate (Se + Sp <= 1), which were left out silently; the
  co-occurrence notes that `--reference` is not used there. Heat maps:
  an undefined corrected phi says so in its tooltip (it said "an item
  found in all or no papers"), and the legend of a hatched cell names
  both reasons.
- Word lists named in `use_vocabularies` (not only checking_stages)
  take `phrases`, and the rule book lists their unused words; the rule
  book splits a pattern that is one non-capturing group
  (`\b(?:a|b)\b`) and lists each "other dimension" once, without
  retired items.
- run.py: no "no Methods part" warning with --all-parts (it said only
  hits before the first heading were kept). With
  `pdf_reading.superscripts` the sentence in hits.csv has plain digits
  and that of --sentences / values.csv superscripts: now documented.
- pdf_quality: a picture stored upside down (top below bottom) counts
  as a page picture. xlsx supplements: part names are read in any
  case ("xl/worksheets/Sheet1.xml").

- values: two whole numbers in square brackets right after a value
  that lies between them are an interval, not a numbered citation
  ("75% [60-85]" lost its lower and upper); interval labels and levels
  are read in any case ("95% ci", "95% Confidence"), and "UI", "PI" and
  a level with a decimal ("95.0% CI") are read after a comma too; a
  hyphen with no space on either side is a range ("0%-85%"). The
  bundled profile has no values; with I2 and kappa entries the values
  on the check sets are unchanged.
- PDF link citations (`pdf_reading.link_citations`): the citation's
  offset and text are taken from the sentence, brackets included
  ("[12]", "(Tong, 2007)"). The offset was that of the first letter or
  digit, so the citation's end ran past it (used for clauses and
  negation). No change on the check PDFs.
- docx / pptx supplements: a tab or line break inside a paragraph is
  read as a space (checklist cells such as "Item<tab>Description" were
  glued into one word), and a text box is read once, as a paragraph of
  its own (it was also inside its anchor paragraph, and read again from
  the mc:Fallback copy). corpus/media_text.py uses the same reader.

- PDF part-heading style: only a style used on more than one page can
  be the part-heading style. The labels of a structured abstract on page
  1 (four parts in one style) won over the real part headings (three
  parts) and were then refused for being on one page, so the paper had
  no part style and its abstract labels were read as body headings. On
  the check PDFs 2 papers change: their abstract sentences now go to
  the abstract instead of the introduction and methods; no hit changes.
- Fixes from a code review (no change to the extraction on the check
  sets): an empty phrase list (`unless_phrases: []` and the like) is a
  profile error, where it made a pattern that matched every sentence;
  the corrected co-occurrence keeps cells that rounding left just below
  0 at 0 (pair_measures failed on the square root); the viewer page
  escapes every "<" in the embedded data ("<!--" could break the
  script element) and refuses a template without a `<script>` tag;
  supplement_cue tries the supplement_pattern of every entry with the
  row's name; outline_titles closes the PDF. Old Office files and RTF
  supplements: each LibreOffice conversion has its own user profile
  (two batches at the same time made conversions fail), and the
  byte-order mark at the start of LibreOffice's text is dropped.
- Check sets can be scored with supplements: `compare.py
  --supplement-hits FOLDER` counts, for items with `supplements: true`,
  the supplement rows with supplement_cue "yes" (as the batch does);
  `run_sets.py` takes a `supplements` folder per set (batch
  --supplements, compare --supplement-hits) and adds a `supplements`
  column to summary.csv. judge.py: `supplement_item`,
  `found_with_supplements` (one rule for batch, export_json, compare).

- PRISMA from supplements counts only the checklist or flow diagram
  itself: profile entries can have `supplement_pattern` (PRISMA: a
  checklist title, the checklist's printed source line, a figure
  caption); supplement_hits/ gets `supplement_cue`, and only rows with
  "yes" count for items with `supplements: true`. A supplement that
  only names PRISMA, or points to the paper's own flow diagram, no
  longer makes PRISMA found.
- ENTREQ checklists given as a supplement count as ENTREQ reported
  (decision by the user): guideline_entreq `supplements: true`, with a
  `supplement_pattern` for the checklist's title.

- PRISMA given as a supplementary file counts (decision by the user):
  items.yaml 0.2.0.dev0, guideline_prisma `supplements: true` and its
  definition. With `batch --supplements`, a PRISMA checklist or flow
  diagram in a supplement makes the item found (paper_item_table.csv,
  paper_items.csv, export JSON); other items stay a flag. judge.py:
  `counts_supplements`; `supplements` must be true or false.

- Supplementary files (decision by the user): `batch --supplements
  FOLDER` reads each paper's supplements from FOLDER/PAPER_ID/
  (src/supplements.py: docx, pptx, xlsx, pdf, txt; old Office formats
  through LibreOffice when installed; images not read) and searches
  them with the profile. paper_items.csv gets `in_supplement` and
  `supplement_evidence`, papers.csv the files read and not read, and
  supplement_hits/ the hits. A flag for a person only: found and
  paper_item_table.csv do not change. corpus/media_text.py uses the
  same readers (xlsx now read without openpyxl).

- QC flags for doubtful PDFs (src/pdf_quality.py): papers.csv gets the
  columns `qc` (ok / check), `qc_reasons` and the numbers behind them
  (private-use and control characters, characters without a Unicode
  map, picture pages without text, characters per page, tables and
  tables not rebuilt); the new qc_review.csv lists the papers to check
  by hand. The papers are read as usual; paper_item_table.csv does not
  change. Tables not rebuilt count only for profiles that read table
  cells.

- PDF citations from internal links (decision by the user): with
  `pdf_reading: {link_citations: true}` (off by default), a citation
  linked to the reference list counts for that entry (src/pdf_links.py,
  rule `pdf_link:...`). Numbered lists: the number in the
  destination's name; author-year lists: the entry at the
  destination's point. A paper's links are used only if 80% of them
  agree with their own text. PDF check sets: 143 of 157 papers with
  links pass the check; no cell changed, 2 new rows.

- Internal: make_map.py split in three: accuracy.py (tiers, Se / Sp,
  corrected rates, the pair correction and their intervals), map_svg.py
  (heat maps) and make_map.py (tables, groups, files). batch.py takes
  item_tiers and load_accuracy from accuracy.py. Output identical.
- Docs: the code overview moved from CLAUDE.md to docs/architecture/,
  one file per area (readers, tables and values, matching, outputs,
  scope decisions, development, known limits) with an overview and a
  module table. CLAUDE.md keeps the aims, principles and working rules.

- Internal: long functions split into named steps, code moved as it
  was. xml_text: `XmlReader` (front, body, back, floats, references)
  behind extract_sentences_xml. pdf_text extract_sentences: `flat_lines`,
  `heading_chain`, `numbered_line`, `starts_section`,
  `part_after_heading`. matcher search: `stage_rows`, `dimension_rows`,
  `merged_row`; assign_use: `use_in_sentence`, `use_from_context`.

- Internal: matches by name (search) and by citation (citations.py)
  share the same steps through public matcher functions (`excluded`,
  `match_fields`, `hit_row`); citations.py no longer imports private
  ones. Output unchanged on the check sets.

- XML tables without a label (decision by the user): named "Table (no
  label: SECTION)" after their section, numbered from the second one
  in a paper ("Table (no label 2: SECTION)"), in the hits `table`
  column, tables.csv and values.csv. Before, the name was empty. The
  `section` column is unchanged. On the check sets: 31 papers, only
  the table name changed (no hit counted for an item changed).

- Internal: profile options (table_text, pdf_reading, scope_rules)
  have their names, defaults and checks in one place
  (src/profile_options.py). One change in behaviour: a profile with
  an unknown `scope_rules` key is now refused, naming the key (before,
  a misspelt key was ignored and its default used). The bundled
  profile is unchanged; output identical on the check sets.

- Internal: the sentences of a paper go to the matcher and to
  citations.py as one `Paper` (src/paper.py) instead of a list per
  field; `citation_rows` now takes a Paper. Output unchanged (checked:
  every sentence, hit, table cell and value identical on the check
  sets, with the bundled profile and with a profile that turns on
  every option), except one fix: hits from an XML table without a
  label now always have their `row` (before, only when another table
  of the paper had a label; 2 check-set papers).

- Where a table hit is, values in the viewer, relation words (decision
  by the user):
  - Hits have three new columns, `table`, `row` and `col` (before
    `human_judgement`): the table's label and the cell's row and
    column with `table_text: cells`; the row (XML) or the table only
    (PDF lines) with `rows`; empty for text. Other columns unchanged
    (checked: every hits file of the check sets identical apart from
    the new columns).
  - `methodtrace export` puts values.csv, when the batch folder has
    one, in the JSON (`values` per paper) and the evidence rows get
    table, row and col: `schema_version` 2. The viewer reads 1 and 2
    and shows the values in a table.
  - values.csv `relation` now also reads words before the number, as
    the sign they stand for ("greater than" >, "at least" >=, "no more
    than" <=, "below" <, "equal to" =, "approximately" ~); the words
    of the relation do not count in `window`.

- Parts in an item's match (decision by the user): an item's `match`
  in items.yaml may name `parts`, so only hits from those parts of the
  paper count (e.g. an analysis planned in the Methods and one done in
  the Results as two items). Rows of a part are in the hits only if
  the profile's include_parts has it. Unknown part names are refused.
  The bundled items do not use it.

- Negation and brackets per dimension (decision by the user):
  `scope_rules.bracket_isolates_negation_dimensions` sets
  `bracket_isolates_negation` for single dimensions (`{measures:
  false}`: a measure named in brackets after a negated sentence is
  negated, while citations in other dimensions keep their brackets).
  Unknown dimensions or non-boolean values are refused. The bundled
  profile does not use it.

- PDF superscripts (decision by the user): a profile with
  `pdf_reading: {superscripts: true}` finds raised digits by their
  character boxes and writes them as superscript digits ("I²",
  "reviews.⁴"). Values then read I² and no longer take an unbracketed
  superscript citation as a value; superscript citations after a full
  stop, also groups with a space between, end the sentence. Matching
  and numbered citations see them as plain digits, as before. Off by
  default; the bundled profile does not use it, and its hits are
  unchanged on every check set.

- Clauses and brackets (decision by the user): with
  `scope_rules.bracket_keeps_clause: true`, a clause delimiter inside
  round or square brackets does not end the clause, so statistics in
  brackets ("(I2 = 48%; 95% CI 20 to 70)") stay in one clause for uses,
  stages, negation and values. The bundled profile sets it to false:
  on the check sets it fixed nothing and changed one tool use for the
  worse.

- PDF reading order by XY-cut (decision by the user): a profile with
  `pdf_reading: {reading_order: true}` puts the running text of each
  page in order by recursive XY-cut (columns left to right, a title
  over two columns first) instead of pdfium's order; the top and
  bottom bands (headers, footers) stay where pdfium put them. Off by
  default; the bundled profile does not use it, and its hits are
  unchanged on every check set. On the PDF check sets it changed the
  order on about a fifth of the pages but did not make the results
  better (see the README).

- PDF numbered headings for the whole paper (decision by the user): a
  profile with `pdf_reading: {heading_numbers: true}` chooses a
  paper's numbered headings as the best chain of numbered lines whose
  numbers follow each other (dynamic programming), instead of line by
  line. A numbered list early in the paper then no longer hides the
  real headings after it, and a missed heading costs less than it
  gains. Off by default; the bundled profile does not use it, and its
  hits are unchanged on every check set.

- PDF tables without a caption (decision by the user): a profile with
  `pdf_reading: {captionless_tables: true}` also takes ruled tables
  that have no caption on their page, from page 2 on. A table at the
  top of a page right after a table is labelled "Table N (continued)"
  and gets that table's header; others are labelled "Table (no
  caption, page N)". Their text goes to tables_figures and their cells
  to `tables.csv`, as for captioned tables. Off by default; the
  bundled profile does not use it, and its hits are unchanged on every
  check set.

- Values (decision by the user): a profile can list values to take out
  (`values`: name, pattern or phrases, parts, window, decimal_comma),
  and `methodtrace batch` then writes `values.csv`, one row per value
  (`run.py --values FILE` for one paper; new module `src/values.py`).
  A value is the first number after its name in the same clause, with
  an interval or range after it, from the text or from table cells
  (name in the column heading, row label or cell). Columns include
  relation (a sign before the number, e.g. ">" for a cut-off), the
  text as written, page, part, section, the sentence with offsets, and
  for tables the caption, row, column and row label. No statistics are
  done. Table rows are marked so that a value is not read twice. The
  bundled profile has no values: its output is unchanged (every hits
  file identical on the check sets). The rule book lists a profile's
  values.
- XML: a line break (`<break/>`) is now a space, so words on two lines
  of a title or table cell are no longer glued ("in theevidence"). On
  the check sets no hit, row or cell changed; only context sentences
  (9 papers) and table cells in `tables.csv` (322 of 16,623 cells on
  e26 and t19).
- Table cells as the unit of matching (decision by the user): a
  profile with `table_text: cells` matches one unit per table body
  cell, "row label | column heading: cell" (`table_grid.cell_units`),
  instead of whole rows (XML) or lines (PDF), so that an item named in
  the row label or the column heading is seen with the value in its
  cell. PDF units come from the rebuilt table cells. Header rows and
  notes are units of their own; a first-column cell is a unit only in
  a row that is otherwise empty. The default (`rows`) and the bundled
  profile are unchanged (every hits file identical on the check sets).
  A profile with another value is refused.
- Table cells (decision by the user): `methodtrace batch --tables`
  writes `tables.csv`, one row per table cell with its row, column,
  spans, role (header / body / note), column heading, row label, text
  and caption; `run.py --tables FILE` does the same for one paper. XML
  tables keep their cells (colspan / rowspan expanded); PDF tables are
  rebuilt from the positions of their text (`src/table_grid.py`): column
  gaps, row gaps and rules, the header above the first rule, landscape
  tables turned, continued parts given the first part's header. On 44
  papers with both PDF and XML, 75% of the XML body cells have a PDF
  cell with the same text, 61% also with the same heading and row
  label. Hits and the paper x item table are unchanged (every hits file
  identical on the check sets). New: `evaluation/tables_vs_xml.py`.
- PDF headings from the outline: when a PDF has an outline
  (bookmarks), a line equal to one of its titles on that page is a
  heading even if the line before did not end a sentence, so a Methods
  heading stored in the middle of a paragraph is found
  ("Methods/design"). Numbered lines and lines in the running-text
  style keep the old rules. On the check sets 34 rows and 2 cells
  changed (one annotated cell: a heading now found as in the XML,
  which gives the same use error; one unannotated paper now has its
  Methods part). A rule that made "Results: ..." headings start the
  results part was tried and dropped (it lost five annotated hits).
- Negation: a numbered citation in square brackets ("not
  straightforward [29]") is a bracket of its own, so a negation outside
  it no longer marks it, as for author-year citations in round brackets
  (decision by the user, seventh review). Citations glued to the text
  ("derived,2") are unchanged. On the check sets 19 rows lost the
  negation flag; 2 cells of unannotated papers changed from 0 to 1; no
  annotated cell changed.
- Versions: the code and the profile are now 0.2.0.dev0 (the rules
  changed since 0.1.1; output rows say so). items.yaml (comments only)
  and the screening criteria keep 0.1.0. CITATION.cff keeps 0.1.1, the
  last release.
- Seventh external review, software part (no row changed on the check
  sets):
  - Phrases: optional words may follow each other or end a phrase
    ("foo [bar] [baz]" matched nothing for "foo" before); a `...` gap
    must have a required word on both sides.
  - Map: the tooltips of `cooccurrence_phi_corrected.svg` show the
    corrected share as a percentage and phi with its own interval; the
    legend of phi maps has room for its labels.
  - Viewer: a check of a strict result is kept apart from the lenient
    one and exported with its mode; notes with line breaks are quoted;
    a file without a known schema version, or without papers, is
    refused; "Not read" is shown in the warning colour.
  - Export: a match text is not marked inside a longer word ("NOS" in
    "diagnoses").
  - Batch: `evidence` in paper_items.csv has one line per hit row (two
    tools in one sentence, or the same sentence in two sections, were
    shown once).
  - `methodtrace export` and `methodtrace rulebook` make the output
    folder if needed. Bundled file locations are in `src/paths.py`.
  - evaluation: `diff_runs.py --rows` keeps rows with the same sentence
    start apart; `run_sets.py` accepts a bundled profile name.
  - Tests: every active item has a `match`; test_cli does not stop
    early when a package import fails.
  - Docs: the rule book's introduction names `include_cited_floats`,
    `dimension_sections` and rows of entries no active item uses; the
    README says which rules are phrases; an outdated comment in
    items.yaml is fixed.
  - Tried on the check sets and not changed (no row changed): clauses
    and `negation_breaks` inside brackets, brackets of the other kind
    left open inside, reference titles matched with case ignored for
    case-sensitive items.
- Negation: `scope_rules.bracket_isolates_negation` (default true, as
  before). With false, a negation in the clause around brackets also
  reaches a match inside them ("Heterogeneity was not assessed (I2)"),
  for profiles such as a future meta-analysis profile. The bundled
  profile sets true; no row changed on the check sets.
- Phrases (`src/phrases.py`): profile entries can list `phrases`
  (and `unless_phrases`, `near_phrases`) instead of regular expressions;
  they are turned into patterns when the profile is read. `methodtrace
  phrase` shows the pattern of a phrase and tries it on sentences.
- Profile: plain names written as phrases (45 tool names; 27 entries
  of guidelines, registries, appraisal tools, CERQual and other
  methods). Rules with context, versions or mixed case stay regular
  expressions. On the check sets (tuning papers, 818 papers with the
  unannotated sets) no paper x item cell changed; a space in a name now
  also matches a hyphen or a dash, so 5 rows were added
  ("mixed-methods appraisal tool", "Grounded-theory") and some matches
  are now whole ("GRADE–CERQual", "Newcastle–Ottawa").
- Profile: plain stage words written as phrases (11 of 17 stage
  patterns; numbered stages, quotation marks, counts and
  "line-by-line", which PDF text may write as "lineby-line", stay
  regular expressions). No cell or row changed on the check sets.
- Profile: plain use words of `tool_uses` and `checking_stages` written
  as phrases (rules with look-behinds, context or a start-of-sentence
  anchor stay regular expressions). On the check sets one unannotated
  paper changed: "reference-management software" is now a use word, so
  two tools get reference management instead of unspecified.
- `methodtrace rulebook` (`src/rulebook.py`): the rules of a profile as
  a rule book people can read, with each item's definition next to what
  the tool counts and the notes from the profile. `docs/rulebook.md` is
  the rule book of the bundled profile; a test checks it is up to date.
  No change to the rules.
- PDF: labels of a structured abstract set as headings ("Methods" in
  bold over the abstract's methods) stay in the abstract when the
  paper's part-heading style is found and the same part's own heading
  comes later. On the check sets: no cell changed, 17 abstract rows no
  longer counted as Methods (tuning papers).
- Zenodo DOI for all versions (10.5281/zenodo.25194295) in
  `CITATION.cff` and the README.
- `examples/`: four made-up example papers (written for the example,
  not real studies), made-up reference values, `fill_workbook.py` and a
  walk-through of batch, workbook, compare and map
  (`examples/README.md`). `tests/test_examples.py` runs the walk-through.
- README: "Try it" and "Evaluation" sections (how the tool is evaluated;
  no accuracy numbers until the evaluation on new papers). The plan of
  the evaluation on new papers will be preregistered on OSF.
- README and CLAUDE.md: the aim is stated as a rough map, with the
  evidence sentences as a starting point for close reading; automatic
  yes / no only for items whose accuracy has been measured.
- Screening: hint `material` in `corpus/screening.yaml` (words that
  suggest material other than qualitative research; a hint, not a
  criterion). The full-text screening workbook has a new column
  `material_sentences` (Methods sentences with the hint).
  `make_fulltext_screening.py --light` writes `light_screening.xlsx`
  for a light full-text check of a whole frame: two questions
  (thematic synthesis named in the Methods; what was synthesised).

- `methodtrace export` (`src/export_json.py`): a batch output folder as
  one JSON file for close reading (format `methodtrace-review`, schema
  version 1), and with `--html` one HTML page with the viewer and the
  data inside it. No change to the rules or to the other outputs.
- `viewer/index.html`: a browser viewer for that JSON (by paper / by
  item, definitions, evidence sentences with the matched words marked
  and their context, rows left out for a suspected negation, and a
  person's check per paper and item, exported as CSV). Packaged with
  the command.
- Dictionary regexes no longer need to work in JavaScript (CLAUDE.md):
  matching stays in Python.

## 0.1.1 - 2026-12-14

No change to the rules or the output: the profile, the items and the
screening criteria stay at 0.1.0, and every result of 0.1.0 is the same
(only `tool_version` in the output rows is now 0.1.1). First release
archived on Zenodo.

### Citation
- `CITATION.cff` (citation data; Zenodo archives each GitHub release
  with a DOI). A test keeps its version equal to `src/version.py`, and
  CI checks that the file is valid.

### Continuous integration
- GitHub Actions (`.github/workflows/tests.yml`) on every push to main
  and every pull request: the tests on Python 3.9-3.13; the tests with
  the exact versions of the evaluations (requirements-lock.txt) and with
  the lowest versions allowed by requirements.txt; and the installed
  command (`pip install .`) on Linux, macOS and Windows.
- The test runner reads the tests' output as UTF-8 (Windows consoles).

### Evaluation scripts
- `evaluation/run_sets.py`: runs batch and compare.py on the check sets
  named in a YAML file (`evaluation/sets.example.yaml`), with a summary
  and the versions used (`run_info.json`).
- `evaluation/diff_runs.py`: cells and hit rows changed between two
  runs, with the disagreement with the reference standard before and
  after. `evaluation/pdf_vs_xml.py`: PDF against XML input on the same
  papers.

## 0.1.0 - first release

First public version. Experimental: performance on new papers has not
been measured yet (see "Evaluation status" below).

### What it does
- Reads one paper, PDF (pypdfium2) or JATS XML (PubMed Central and
  publishers), splits it into sentences, and finds the part (Abstract,
  Introduction, Methods, Results, ...) and section of each sentence.
- Searches the sentences with a YAML profile and writes one CSV row per
  sentence and item, with two sentences of context before and after, the
  rule that matched, and empty columns for a person's judgement.
- First profile: thematic synthesis (Thomas & Harden 2008), with items
  for the stages of the method, tools (with what each tool was used for),
  reporting guidelines, registration, quality appraisal, outputs such as
  codebooks and thematic maps, other synthesis methods, and citations.
- Tools: the `use` column (reference management, screening, data
  extraction, quality appraisal, analysis, record keeping, `unspecified`,
  `unassigned`) and the `use_basis` column (stated, context, unspecified,
  conflict), for strict and lenient counts.
- Citations by name, by number in papers with numbered references, and
  through `<xref rid>` in author-year XML papers.
- Negation is flagged (`negation_suspected`), not hidden.
- Reference-standard tools: workbooks for annotation
  (`annotation/make_workbook.py`, `upgrade_workbook.py`) and a comparison
  that prints recall and precision per item (`annotation/compare.py`).
- Corpus tools: sampling from OpenAlex, downloads from Europe PMC and
  the PMC AWS bucket, screening workbooks, a fixed tuning / evaluation
  split.
- Every output row carries `tool_version` and `profile_version`.

### Batch runs, the map and installation
- `src/batch.py`: runs many papers (files or folders) in one command and
  writes per-paper hits, `papers.csv` (reading problems, Methods word
  count), `paper_items.csv` (found yes / no with evidence sentences) and
  `paper_item_table.csv` (paper x item, 1 / 0; strict columns for tool
  items). A file that cannot be read is recorded and the batch goes on.
  The profile is read once, so a batch is faster than one run per paper.
- `src/judge.py`: the rule that turns hits into "found" for each item.
  `annotation/compare.py` uses it, so the table and the evaluation
  use one rule.
- `src/make_map.py`: the map from a paper x item table: raw rates with
  Wilson intervals; tiers from the measured Se / Sp (auto, map,
  not_estimable, person; the cut-offs decided for the evaluation);
  corrected rates (Rogan-Gladen) with Monte Carlo intervals for items in
  the auto and map tiers; rates by group (`--papers`, `--by`, also by an
  item column); co-occurrence of items (CSV and an SVG heat map).
- Corrected co-occurrence in `make_map.py` for pairs of items in tier
  auto or map (errors assumed independent between items given the true
  values), with Monte Carlo intervals and a second heat map;
  `compare.py --pair-errors` checks that assumption on an evaluation
  sample.
- What was synthesised (dimension `synthesised_data`; items
  `data_all_findings_text`, `data_participant_quotes`,
  `data_author_interpretations`): all results / findings text,
  participant quotes, authors' interpretations. Not annotated yet:
  evidence for a person until measured on the 2021-2025 sample.
- Installable with pipx or pip (`pyproject.toml`): one command,
  `methodtrace`, with `run`, `batch`, `map`, `profiles`, and (with the
  `annotation` extra, which adds openpyxl) `workbook`,
  `upgrade-workbook` and `compare`. The bundled profile can be named
  (`thematic_synthesis`) instead of given as a path. The scripts in
  `src/` and `annotation/` can also be run directly.

### Checking by several people and four q markers
Twelve reference-standard items that were drafts now have rules in the
profile. Evidence for a person until measured on the 2021-2025 sample.
- Dimension `checking`: Independent ("two reviewers independently
  screened", "in duplicate", "double coded"), Discussed ("resolved by
  discussion", "consensus", "the team met"), Third person ("a third
  reviewer", "arbitration"; "another reviewer" only near a
  disagreement), Checked ("checked by a second reviewer", "verified",
  "a 20% sample was screened by a second reviewer"), Agreement statistic
  (kappa, % agreement, ICC, or why it was not calculated). The stage of the check (selection or analysis) is given
  in the `use` column from its own word list (`checking_stages`), with
  the same nearest-word rules as tool uses, except that the section
  heading comes before the sentences around the hit
  (`use_heading_first`).
- Items: check_selection_independent, check_selection_checked,
  check_selection_discussed, check_selection_third_person,
  check_selection_agreement_statistic, check_analysis_independent,
  check_analysis_checked, check_analysis_discussed (matched by item and
  stage; judged once, no strict column). Two checks in one sentence share
  their stages (the "other tool in the sentence" rule is for tools
  only).
- Dimension `q_markers`: "Themes emerged" (q_themes_emerged),
  "Inductive" (q_inductive), "Going beyond" (q_going_beyond) and
  "Reflexivity" (q_reflexivity; not as a criterion of an appraisal
  checklist, nor the authors of the primary studies).
- check_analysis_checked and q_reflexivity are marked
  `person_decides: true` in items.yaml (decision by the user): the map
  (`make_map.py`, new option `--items`) puts them in tier `person`,
  whatever their measured accuracy.
- Profile options: `use_vocabularies` (a dimension's own word list for
  the use) and `use_heading_first`. Tool uses are unchanged.

### Rule changes from the last review
From an external review (December 2026). Each change was tested alone
on the annotated and on unannotated papers; no result on the annotated
papers changed.
- PDF headings: a numbered line ending with "?" is a list item, not a
  heading; a numbered common heading ("3 | RESULTS") is taken even
  when a numbered list before it pushed the count too far, and the
  count starts again from it; a methods-like heading right after the
  keywords starts the Methods part.
- Meta-aggregation: not counted when the JBI guidance is cited for the
  appraisal checklist, data extraction or PICo (unless the sentence
  names meta-aggregation).
- EndNote written with its version glued on ("EndNoteX9").
- Framework synthesis / analysis: not counted in a list of study
  designs or analysis methods (as the other methods).
- Manual: "analysed manually", "manual analysis / synthesis", "manual
  colour coding".
- Appraisal tools: AMSTAR / AMSTAR 2, Newcastle-Ottawa Scale, QATSDD,
  "Cochrane risk of bias assessment tool".

### Fixes from a second review
From a second external review (December 2026), each change tested
alone; results on the annotated papers changed only where noted.
- Citations: only tool names are masked before citation numbers are
  read ("NVivo12"); the checking patterns had hidden citations such as
  "Both authors coded [3] the studies".
- compare.py: the "use_basis empty" warning uses the tool-item rule of
  judge.py, so checking items no longer get it.
- compare.py --pair-errors: errors on two items are compared within the
  four groups of reference values (A yes / no x B yes / no), as the
  corrected co-occurrence assumes independence given the true values;
  pooled over the groups, two items whose errors differ between yes and
  no papers looked dependent. New column `by_reference`.
- An item listed twice in the profile (two entries with the same name):
  the matches of both entries make the row, so "resolved by a third
  reviewer ...; coding arbitrated by ..." gives both stages. Negation is
  now set per entry.
- Inductive: "not inductive" and "deductive rather than inductive" are
  negations; only "without a priori codes" keeps its negation.
- Reflexivity: not the authors of the primary studies ("labels used by
  the authors in the primary studies ... disciplinary backgrounds"; one
  annotated disagreement less).
- Checking stage from a heading that names both stages, with no stage
  near the hit: `unassigned` (conflict), not `unspecified`.
- `methodtrace workbook` and `upgrade-workbook` use argparse: `--help`
  works, `--items` can be given, OUT must be .xlsx.
- upgrade_workbook: a retired item is kept only if the old workbook has
  it (before: all retired items if it had one); for an item renamed from
  several old ids, an empty old row no longer blocks a filled one.
- make_map: no interval for a corrected phi that is not defined; the
  heat map leaves room for long turned labels.
- Authors' contributions are read for checking by several people
  (decision by the user; CRediT statements are common in recent
  papers): profile option `dimension_sections` keeps hits of a
  dimension in sections whose title matches its pattern, whatever the
  part ("Authors' contributions", "Contributions of authors",
  "Contributorship", "CRediT authorship contribution statement"; not
  "Contributor information"). The XML reader reads contribution
  footnotes (`<fn fn-type="con">`, also in the front matter) as a back
  matter section "Author contributions". Discussed and Checked leave out
  the writing of the manuscript ("read and agreed to the published
  version", "accountable for", "results and discussion") and CRediT
  role lists ("validation, AB; formal analysis, CD").
- Tiers in the batch output (decision by the user): `batch.py
  --accuracy RESULTS.csv` writes item_tiers.csv (tier, Se, Sp, PPV,
  reference counts, person_decides) and a `tier` column in
  paper_items.csv. make_map gives PPV next to Se and Sp (decision by the
  user) and writes item_tiers.csv too.
- Discussed: not "discussion articles / pieces / documents" (a study
  type in eligibility criteria).
- pyproject.toml: the `exclude-package-data` line for the annotation
  scripts is gone (they were packaged anyway).
- Steps done by different people are not joined (decision by the
  user): profile `scope_rules.agent_breaks` is a pattern of agent
  phrases ("by one reviewer", "by two authors"); two step cues with such
  a phrase between them are not joined into one use ("screened by one
  reviewer and coded independently by two" gives analysis only for
  "independently"). No change on the annotated or unannotated papers.
- PDF: table text read as running text is moved to `tables_figures`
  (section "Table text (PDF)"), so it leaves the Methods. Two narrow
  signs: a sentence that starts like a table row (two or more numbers
  or empty cells "-" and a short capital abbreviation among its first
  six words, no word starting with a small letter among the first
  three), or "Table N (continued)" followed by column headings. A short
  row read as a heading is moved too. PDF evaluation papers: 49 -> 47
  disagreements (two false hits from a table of included studies); no
  other annotated change; on 150 unannotated PDFs only table rows moved.
- From a third review: `compare.py --pair-errors` no longer fails when
  writing its CSV (the `by_reference` column was missing from the
  header; now tested through the command). Table text: a table row read
  as a heading gives the sentences after it back the section before it
  (so stages and uses still come from the real heading); numbered
  headings are never moved; a dash right after the first word is a
  separator, not an empty cell ("2.3 - DATA SYNTHESIS", "CASP - 2
  reviewers ..."); "(continued)" counts only with "Table N"; a word
  starting with a small letter among the first four words (was three)
  stops a row. Contributions sections: numbered titles ("5. Authors'
  contributions", "6 | AUTHOR CONTRIBUTIONS"), "CRediT author
  statement", "Author roles", "Contributions of the authors" (also as
  PDF / XML back matter headings). No annotated result changed.

### PDF tables, figures and captions by layout

- New module `src/pdf_layout.py` (decision by the user: full PDF
  support). It reads each character's box and size from pdfium and
  finds captions ("Table 2.", "Figure 1:", "Fig. 3", "Table 1
  continued"), the table after each table caption (up to where the
  running text starts again) and the text inside the drawings and
  pictures of a page with a figure caption. These lines leave the
  running text and come back as rows in `tables_figures` with the
  caption's first line as the section, as in the XML reader: a table of
  included studies gives no Methods hits, and a figure cited from the
  Methods is kept (also text inside it, which the XML does not have).
  Boxes ("Box 1") stay running text. When nothing is found the text is
  exactly the same as before (checked on 194 PDFs).
- A table of contents line ("Figure 1 ........") no longer counts as a
  citation of the figure.
- Results (tuning numbers): PDF evaluation papers e26 47 -> 42
  disagreements, t19 29 -> 27; XML results unchanged. PDF vs XML on
  the same 194 papers (cells found in only one of them): 106 -> 83.
  No Methods hit was lost where the XML has it. Reading a PDF takes
  about 0.3 s (was 0.07 s).

### Fixes from a sixth review
- Negation no longer reaches past ", and", ", but", ", so" or " and " when both
  sides are clauses (`scope_rules.negation_breaks`,
  `negation_break_clause`): "Grey literature was not searched, and
  EndNote was used" now finds EndNote. A list of names ("We did not use
  NVivo, Atlas.ti, and MAXQDA") stays negated. Uses do not change.
- `make_map --reference`: paper ids are linked as in compare.py (the
  same id, or a batch id ending with "-" + the id); no paper in common
  stops, papers not linked give a warning.
- `make_map --reference`: the intervals now also draw the share of the
  papers with a reference value (Jeffreys beta), so they are for the
  papers behind the frame, like the Wilson intervals of the raw rates.
  Point estimates are unchanged.
- `compare.py --papers papers.csv`: papers the batch could not read are
  left out, as in the map.
- `batch.py` refuses `--accuracy` with `--all-parts`; papers.csv has a
  new column `all_parts`, and make_map refuses `--accuracy` for such a
  run. batch stops if the output folder has hits files of other papers.
- methods_length: papers without a Methods part ("0 no methods") and
  unread papers are left out of the thirds.
- Removed the unused `make_map.corrected_interval`.

### The map: changes from a fifth review (statistics)
- `map --reference REFERENCE.csv` (new `compare --reference-table`):
  papers with a reference value are counted by it, the others corrected
  (Rogan-Gladen), weighted by their numbers. Tuning papers in the map
  are no longer corrected with the Se of new papers.
- `differences.csv` (with `--by`): group minus first group, with an
  interval from shared Se / Sp draws (non-differential error), for
  comparing periods.
- Corrected co-occurrence: the share of both is kept within its Frechet
  bounds, so no cell is negative and the margins equal the corrected
  rates of rates.csv (before, negative cells were set to 0 and the
  table rescaled, which moved the margins).
- Draws where phi is not defined (an item's corrected rate 0 or 1) are
  counted in the note; before they were left out silently.
- A warning when the accuracy file comes from fewer than 80 papers (the
  tier counts assume an evaluation sample of about 80-100).
- `cooccurrence_phi.svg` (and `_corrected`): phi on a diverging scale
  (blue / grey / red, arms with matched lightness steps).
- `--cooccurrence-by COLUMN`: co-occurrence within groups
  (`cooccurrence_by.csv`); a batch papers.csv adds `methods_length`
  (thirds of the Methods word count) to check associations within
  Methods length.
- Docs: co-occurrence of items a person decides comes from the reference
  table of a random sample; `--by ITEM` corrects only the rated item.
- `compare --pair-errors` docstring: shared errors where both reference
  values agree push the corrected co-occurrence up, where they differ
  down.

### Fixes from a fifth review (software)
No annotated result changed (one new hit row in round 2, in an
authors' contributions note, for a cell that was already found).
- XML author-year citations: each `<xref>` is placed by its position in
  the text, so a citation that is only a year ("Sandelowski and Barroso
  (<xref>2007</xref>)") goes to its own sentence, not to an earlier
  sentence of the paragraph that mentions the same year (a search date),
  and its clause and negation are read where it stands.
- XML authors' contributions are read in more layouts: a `<notes>` with
  its own title (Declarations > "Authors' contributions"; notes-type
  author-contribution), a `<fn-group>` inside `<notes>` or a section,
  and a `<fn fn-type="con">` with its text written straight in it.
- Figure ranges with letters: "Figures A1–A3" and "Figures A1–3" are A1
  to A3 (not figures 1 to 3 of the main text).
- PDF: a two-line heading whose first line runs on ("2.1 | SEARCH
  STRATEGY AND" / "SUMMARY") is joined even if the second line is a part
  name; "Summary" (or "Abstract") inside the body keeps the part, as in
  the XML reader.
- PDF layout: a line ending with a superscript citation ("below.12")
  ends a sentence (tables stop there).
- `upgrade-workbook` refuses a NEW file that is not .xlsx (it crashed
  after writing it). `workbook` refuses the same paper id twice.
  `compare` links a hits file to the exact paper id before trying a
  prefix ("sub-paper-1" vs "paper-1").
- `compare --results FILE` writes the results table as a CSV for
  `batch` / `map --accuracy`. A file with no accuracy rows (e.g. the
  disagreements file) is refused instead of being silently ignored;
  summary lines are never read as result rows.
- make_map: the heat map is wide enough for its title and legend with
  few items; a pair with no paper says so in the note.
- An item listed twice in a profile with `pattern_if_listed` on one entry
  only no longer fails (KeyError); citations give one row for it.
- Full-text screening workbook with no papers no longer fails.
- Docs: README (check the 1 / 0 judgements too until accuracy is
  measured), citations.py and profile comments on author-year XML.

### PDF reading: lists, and fixes from a fourth code review
- Lists without full stops in a PDF: a new item ("2. ...", "• ...")
  or a capitalised line after an item starts a new sentence when the
  first word of the line would have fitted at the end of the line
  before it (the break was meant). Needs the layout (pdf_layout
  `line_room`: room left at the end of each line, against the right
  edge of lines that start near the same left edge). Tuning numbers:
  no cell changed; 20 rows in 194 PDFs lost text glued from footers or
  the next item.
- Characters outside the Basic Multilingual Plane (two UTF-16 units in
  pdfium's page text) no longer shift the match between pdfium's text
  and the character boxes; in two papers the rest of the page lost its
  boxes (fonts, captions, tables). Now every character is matched.
- A numbered heading with "|" ("2.3 | Data synthesis") or starting with
  a digit ("3 RESULTS") ends a table in a PDF.
- "Fig.1", "Table2", "Stage2" and "version 2" are not superscript
  citations in the "Other cited criteria" pattern.
- A caption's own label decides whether the figure is kept ("Figure 2
  ... as in Figure 1" is figure 2); labels such as "Figure A1" are read.
- Two heading lines are joined only if the first looks like the start of
  a heading (numbered, capitals, or short with a capital), not after a
  line-end hyphen.
- "ref. 12-13/2" is not a citation; "refs. 3; 6" is.
- A table of contents with "……" leaders does not cite a figure.
- batch: an unexpected error in one paper is written in papers.csv and
  the batch goes on (`--stop-on-error` to stop); a file named twice is
  read once; ids that differ only in case are refused (one hits file on
  Windows and macOS).
- make_map: a group with no paper for an auto / map item says so in the
  note.
- Speed: `line_room` uses the lines sorted by left edge (one long PDF
  11 s -> 3.4 s).

### PDF reading: four causes of PDF vs XML differences

Found by comparing the XML and PDF results cell by cell on the same 44
annotated papers (11 cells differed).
- Superscript citations glued to a word ("checklist for qualitative
  studies18") count like "[18]" in the "Other cited criteria" pattern
  (profile).
- Citations written as "refs. 12–14" or "(ref. 23, p.195)" are found by
  number (citations.py `WORDS`; not "ref. 10/145/01", not decimals).
- Line-end hyphens: an adverb ending in "-ly" that the paper uses, then
  a word of four letters or more, keeps the hyphen ("previously-
  validated", "commonly-occurring", "early-onset"; the only three cases
  in 194 PDFs).
- An abstract without an "Abstract" heading (labels such as
  "Background." / "Methods:" in the text on page 1, two or more
  different labels): part abstract from the first label to at most
  three sentences after the last one, stopping at a heading,
  "Keywords" or the end of page 1.
- Results (tuning numbers): XML unchanged; PDF e26 40 -> 38, t19 27 ->
  27 (the hyphen fix gives the PDF the same false hit as the XML: +1;
  the abstract fix removes one: -1). PDF vs XML on 194 papers: PDF only
  33 -> 31, XML only 19 -> 16; every changed cell now agrees with the
  XML.

### PDF headings by font

- `src/pdf_layout.py` also gives each line its font (name from pdfium)
  and size; the running-text style is the font and size of most
  characters in long lines. Fonts are used only when at least two lines
  named like a body part ("Methods", "2 | RESULTS") are set in another
  style than the running text.
- Then a line in the running-text style is not a heading if it is a
  top-level numbered line that is not a part name ("2. Caregivers ...",
  a numbered list item) or a guessed heading of six words or more (the
  start of a sentence). Shorter lines keep the old rules, because some
  papers set subheadings in the running-text font.
- A heading over two lines in the same heading style is joined ("2 |
  CHALLENGES ENCOUNTERED" + "IN APPLYING EXISTING METHODS"), if the
  lines are in capitals, the first ends with a word such as "of", or the
  second starts with a small letter (up to 100 characters).
- The paper's part-heading style, checked for each paper: the font and
  size shared by headings of at least three different parts
  ("Introduction", "Methods", "Discussion") on more than one page. A
  part name in another style ("Results" in italics inside the Methods)
  is a subsection, not a new part, if it comes after a heading in the
  part style and before the part's own heading in the part style. If
  the part headings do not share one style, nothing changes. (A first
  form, "the most common style of the part names", lost Methods hits in
  4 papers, and the labels of a structured abstract on page 1 can share
  a style: hence three parts, two pages, before and after.)
- Results (tuning numbers): XML results unchanged; PDF e26 42 -> 40
  disagreements (two cells found: "Limitations" subsections had ended
  the Methods), t19 27. PDF vs XML on the same 194 papers: cells found
  only in the XML 50 -> 19, only in the PDF 33 -> 33; no cell lost
  where the XML has it.

### Versions in this release
The code, the profile (`config/profiles/thematic_synthesis.yaml`), the
reference-standard items (`annotation/items.yaml`) and the screening
criteria (`corpus/screening.yaml`) are all 0.1.0. Before the release they
were numbered separately: 0.1.0 is tool v0.39 (plus the batch, map and
installation work and the last review changes above), profile 0.12.0,
items 0.7.0 (plus the three synthesised-data items) and screening
criteria 0.6.0 of the development notes. Workbooks
made before the release show the old item numbers (e.g. 0.6.1).

### Evaluation status
- Evaluation round 1: 26 papers (2010-2015), tool v0.26 frozen.
- Evaluation round 2: 100 papers (2016-2020), tool v0.34 frozen, blind.
  These blind numbers are the primary results so far; they will be
  reported with the software paper.
- After each round the rules were revised on the same papers
  (post-evaluation revisions 1, 2, 2b and 2c). All 145 annotated papers
  are now tuning papers, and numbers on them are optimistic.
- Next: an evaluation on a new sample of papers from 2021-2025.

### Requirements
Python 3.9 or newer (tested 3.9-3.13 on Linux), PyYAML, openpyxl and
pypdfium2 5.x (`requirements.txt`). The exact versions used for the
evaluations are in `requirements-lock.txt`.

### Development history before the release
Development versions v0.1 to v0.39 (December 2026) were not released.
Their detailed history is kept in the authors' development notes and
will be summarised with the software paper.
