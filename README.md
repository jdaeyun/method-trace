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

> **Status (release 0.5.0): experimental. Accuracy on new papers has not
> been measured yet.** Check the result for a single paper against its
> evidence sentences; "no hit" does not mean "not reported". For rates
> over many papers, judge a random sample of them and use
> `map --reference`, which corrects the tool's error.
> The transparency profile (the default) was tuned on open access papers
> of 2023 from PubMed Central (mostly biomedical and life sciences); a
> blind sample of 2025 papers is being labelled. The profiles for
> qualitative evidence syntheses and for target trial emulation are
> drafts and on hold. Changes: [CHANGELOG.md](https://github.com/jdaeyun/method-trace/blob/main/CHANGELOG.md).

## What it does

| | Command | What you get |
|---|---|---|
| **Read** | `parse` | The text of PDF and XML papers by part and section, with tables, as JSON or Markdown |
| **Find** | `run`, `batch` | For each paper and item 1 / 0, with the evidence sentences and their context; the default items are transparency statements (competing interests, funding, registration, data and code sharing, reporting guidelines) |
| **Look** | `export` | One HTML page to read the evidence in and to record your own checks |
| **Estimate** | `workbook`, `compare`, `map` | A random sample to judge, and from it corrected rates, differences between groups and co-occurrence, with intervals |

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
  0.4 seconds per PDF (300 papers of 11 pages on average, one core of a
  2.1 GHz server). No text leaves the computer.
- **PDF reading measured against XML.** On 2000 research articles, drawn at
  random and read with release 0.5.0, 99% of the running text was found,
  95.7% of the words were in the same part as in the XML of the same
  paper, and 96% of the table cells had the same text, but only 84% also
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
  standard is an Excel workbook.
- **OpenAlex and PubMed Central.** Scripts draw a random sample of papers
  and download them: [docs/corpus.md](https://github.com/jdaeyun/method-trace/blob/main/docs/corpus.md).

## How it reads a PDF

A PDF stores characters and their places on the page; most do not say what
is a heading, running text or a table. MethodTrace works this out in steps,
by rules only (no machine learning):

1. **Characters.** pdfium gives each character with its position, size and
   font. Signs that some fonts store wrongly (minus, ±, ≥, μ) are found by
   the name or the shape of the glyph.
2. **The paper's own look.** The size and font of most of the text are
   those of the running text of this paper. Other text is judged against
   them, not against a template of the journal.
3. **Headings and parts.** Lines that stand out by font, size, space or
   number are headings. Common names ("Methods", "Patients and methods")
   and the order of the sections give the part of each sentence.
4. **Tables and figures.** A caption, lines drawn on the page, and gaps
   mark off the area, which is taken out of the running text. Gaps shared
   by many lines give the columns, and distances and drawn lines the rows.
   What the cells hold (words, values, "95% CI") helps to tell headings
   and row labels.
5. **Checks.** Notes say when little text was found, letters are garbled, or
   a table could not be rebuilt.

The rules were written by comparing the PDF and the XML of the same
papers, and measured on others. All of them, with what was tried and left
out: [docs/architecture/pdf.md](https://github.com/jdaeyun/method-trace/blob/main/docs/architecture/pdf.md).
How the result compares with GROBID and Docling, and when to use those:
[docs/pdf_tools.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_tools.md).

## Install

You need Python 3.9 or newer. With [pipx](https://pipx.pypa.io/),
MethodTrace gets its own environment and one command, `methodtrace`:

    pipx install methodtrace

or, with the reference-standard workbook commands (`workbook`,
`upgrade-workbook`, `compare`; they need openpyxl):

    pipx install "methodtrace[annotation]"

`pip install methodtrace` (or `"methodtrace[annotation]"`) works the
same way in a virtual environment. From a copy of this repository,
`pipx install .` or `pipx install ".[annotation]"` installs the code as
it is on main. Running the scripts from the repository, and the tests:
[Run from the repository](#run-from-the-repository) below.

## Quick start

    methodtrace --version
    methodtrace profiles
    methodtrace items
    methodtrace run transparency paper.pdf hits.csv
    methodtrace batch transparency papers/ --out results/
    methodtrace export results/ --html review.html
    methodtrace parse papers/ --out parsed/ --parts methods,tables --format md
    methodtrace map results/paper_item_table.csv --out map/
    methodtrace rulebook transparency --out rulebook.md
    methodtrace phrase "free cod*" --try "Free codes were made."
    methodtrace workbook standard.xlsx paper1.pdf paper2.pdf
    methodtrace workbook judged.xlsx --from-batch results/ --sample 100
    methodtrace compare standard.xlsx results/hits/*.csv
    methodtrace upgrade-workbook standard.xlsx standard_new.xlsx

A profile can be named (`transparency`, `thematic_synthesis`, `cerqual`,
`target_trial_emulation`: the bundled ones) or given as a YAML file. Each command
takes the options described below (`methodtrace COMMAND --help`).

> **Which items file a command uses.** `batch` and `rulebook` take the
> items file the profile names, and `batch` records it in `papers.csv`
> (column `items_file`). `export`, `map` (the `papers.csv` next to the
> table) and `compare` (with `--papers`) then use the recorded one when
> `--items` is not given, and warn when `--items` names another.
> So does `workbook --from-batch`. `workbook` with papers named, and
> `upgrade-workbook`, know of no batch run: for a
> profile other than transparency give them `--items items_ts`,
> `--items items_cerqual` or `--items items_tte` (see the table below).
> Without a recorded file and without `--items`, every command uses
> `items_transparency.yaml` (the default profile).

## Profiles

| Profile | `--items` name | Status | Parts read | Rule book |
|---|---|---|---|---|
| `transparency` | `items_transparency` (default) | the default profile; draft, tuned on a development sample, blind sample being labelled | the whole paper but title, keywords and references, back matter and front-matter statements included; figure captions (guidelines only) | [rulebook_transparency.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_transparency.md) |
| `thematic_synthesis` | `items_ts` | on hold; tuned on 145 papers, not evaluated on new ones | Methods; authors' contributions (checking by several people); figures cited from the Methods | [rulebook_ts.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_ts.md) |
| `cerqual` | `items_cerqual` | draft, on hold; not evaluated | the whole paper but the references, tables included; supplements with `--supplements` (levels and table names) | [rulebook_cerqual.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_cerqual.md) |
| `target_trial_emulation` | `items_tte` | draft, on hold | Methods; figures and tables cited from the Methods; data / code availability sections | [rulebook_tte.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_tte.md) |

**Transparency** (the default profile; draft): indicators in the whole
paper, not tied to one method or field (though tuned on papers from
PubMed Central only): a competing-interests statement, funding received,
registration, data shared, code shared, and a reporting guideline
followed, each about the paper's own study. It reads the back matter
and the statements kept in the front matter of the XML (funding,
author notes). Its word lists were written on a development sample and
have not been evaluated:

    methodtrace batch transparency papers/ --out results/

Its rule book is [docs/rulebook_transparency.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_transparency.md).

The two profiles for qualitative evidence syntheses that follow are **on
hold**. Whether their items are the right ones, and what counts as
reporting them, is a question for qualitative methodologists; until it is
settled their items may change and their counts should not be read as
measures of good reporting. They stay in the
package because they can still be run, and as examples of how a profile is
written.

**Thematic synthesis** (Thomas & Harden 2008; on hold): how qualitative evidence
syntheses that use thematic synthesis report their methods (tools and
what they were used for, the three stages, checking by several people,
citations, markers of the analysis approach). The rules are in a YAML
profile and `annotation/items_ts.yaml` (bundled name `items_ts`, which
`batch` and `rulebook` use for this profile); to read them, see the
[rule book](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_ts.md): for each item, the definition a person
uses next to what the tool counts (its patterns split into their
alternatives, its conditions, and the notes on why). It is made from the
two files (`methodtrace rulebook`), so it always shows the rules in use;
make it again after changing them:

    methodtrace rulebook thematic_synthesis --out docs/rulebook_ts.md

**GRADE-CERQual** (draft, on hold): how a qualitative evidence synthesis
reports its GRADE-CERQual assessments, mostly in the exact words of the
guidance (Lewin et al. 2015; the Implementation Science series, 2018).
The items follow the reporting questions of Wainwright et al. (2023,
Health Research Policy and Systems 21:77): the approach named (and in
the title or abstract), the guidance cited, "confidence" used, the four
components, the four levels of concern and of confidence, and the
Summary of Qualitative Findings and Evidence Profile tables named; two
signals for a person (CERQual named under quality appraisal; coherence
described as consistency across studies). It reads the whole paper but
the references, tables included, and counts a word also in a negative
sentence ("no or very minor concerns" is a level). Not evaluated:

    methodtrace batch cerqual papers/ --out results/ --supplements supplements/

Its rule book is [docs/rulebook_cerqual.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_cerqual.md).

**Target trial emulation** (draft), for observational
studies that emulate a target trial. It counts what the Methods report
of the trial protocol (eligibility, treatment strategies, assignment,
start and end of follow-up, outcomes, causal contrast, analysis) and a
few design and transparency items, and it also reads tables that the
Methods cite (the protocol is often given as a table). Its word lists
have not been evaluated. The profile names its own items file
(`annotation/items_tte.yaml`), which `batch` and `rulebook` use when
`--items` is not given:

    methodtrace batch target_trial_emulation papers/ --out results/

Its rule book is [docs/rulebook_tte.md](https://github.com/jdaeyun/method-trace/blob/main/docs/rulebook_tte.md).
This profile is on hold: its evaluation waits.

### Writing rules as phrases

Rules can also be written as phrases instead of regular expressions.
An entry of the profile lists them under `phrases` (and `unless_phrases`,
`near_phrases`; `phrases` in stages and in the use word lists); they
are turned into patterns when the profile is read:

    - name: Card sorting
      phrases: ["card sort*", "[the] pile sort*"]
      unless_phrases: ["card sort* ... survey"]

In a phrase, a space stands for spaces or hyphens ("line by line" also
finds "line-by-line"), `cod*` for any ending (code, codes, coding),
`screened/screening` for either word, `[the]` for a word that may be
missing, and `...` for up to 5 words between (`...2` for up to 2), in
the same sentence. A phrase starts and ends at a word edge. Try phrases
before adding them:

    methodtrace phrase "card sort*" "[the] pile sort*" --try "We used card sorting."

The thematic synthesis profile writes its plain names, stage words and use words
as phrases; rules with context, look-behinds or versions stay regular
expressions. A rule rewritten as phrases is a change to the rules,
checked like any other.

## What the reader and the matcher do in detail

What they try to do; each step can go wrong, and
how often has not been measured on new papers. The examples of words (tools,
stages, checking) come from the thematic synthesis profile, which uses
most of these options.

- Read the text of one paper and split it into sentences: a PDF (with page
  numbers) or a JATS XML file (as from PubMed Central; sections come from
  the XML's own tags)
- Search the sentences with a YAML profile: tools, guidelines, citations,
  outputs, and the stages of the method (in the wordings the profile
  lists, and, as separate items, named in the original words of Thomas & Harden:
  "line-by-line coding", "descriptive themes", "analytical themes")
- Suggest what each tool was used for (reference management, screening,
  data extraction, quality appraisal, analysis, record keeping such as an
  audit trail or a reflexive journal). `unspecified` means the
  paper does not say ("Data were managed in NVivo"); `unassigned` means the
  tool cannot decide. The `use_basis` column says where the use came from:
  `stated` (in the same sentence), `context` (heading or nearby sentences),
  `unspecified`, or `conflict`
- Find checking by several people (independent work, checking by a
  second person, discussion, a third person who settles disagreements,
  agreement statistics), with the stage it belongs to (selection or
  analysis), and markers of the analysis approach ("themes emerged",
  inductive analysis, going beyond the primary studies, reflexivity)
- Keep only hits in the Methods part of the paper (change this with
  `include_parts` in the profile, or keep all with `--all-parts`); the
  thematic synthesis profile also reads the authors' contributions for
  checking by several people (`dimension_sections`)
- Suggest the analysis stage for each hit, or `unassigned` when it cannot decide
- Mark hits that may be negated (for example, "NVivo was not used")
- Keep two sentences before and after each hit as context
- Find the part (Introduction, Methods, ...) and section of each sentence
  from lines that look like headings, numbered ("2 | METHODS") or not
- In PDFs, look for tables, figures and their captions from the layout of the
  page (character boxes, sizes, drawings) and take them out of the
  running text, as in XML: table rows and text inside figures go to
  `tables_figures` under their caption, so that a table of included
  studies gives no Methods hits, and a figure cited from the Methods is kept
- In PDFs, use fonts to tell headings from text: a numbered list item or
  the start of a sentence set in the running-text font is not a heading,
  and a heading over two lines is joined
- Write a CSV file with empty columns for your own judgement and notes
- Run many papers at once and write a paper x item table: for each paper
  and item, whether the tool found the item (1 / 0), with the evidence
  sentences in a long table next to it

The paper x item table says what the tool found; which items
can be counted as "reported" without a person's check depends on each
item's measured error, which has not been measured on new papers yet.

Known limits of PDF reading: running headers and page numbers are removed
only when they repeat; two-column pages are read in the order stored in
the PDF (unless `reading_order` is set, below); a hyphen at the end of a
line is kept or dropped by simple rules, which are sometimes wrong;
section names are a guess; a table with neither a caption nor rules
stays in the running text, unless it continues a table of the page
before in smaller letters (a few simple rules move rows that look like
table rows). Use
`--sentences` to see what was read.

## Try it

[examples/](https://github.com/jdaeyun/method-trace/blob/main/examples/README.md) has four made-up papers (written for the
example, not real studies) and made-up reference values. Its README
walks through the whole flow: run the tool on the papers, fill in a
reference-standard workbook, compare, and make the map. One paper shows
a known limit (a Methods heading with an unusual name, so its methods
are missed).

## How to use it

The commands below are the `methodtrace` commands. From a copy of the
repository, `python src/run.py`, `python src/batch.py`,
`python src/make_map.py`, `python src/export_json.py` and
`python annotation/compare.py` (and so on) are the same code with the
same options.

The examples below use the default profile, `transparency`. For another
profile write its name in its place; `workbook` and `upgrade-workbook`
then also need its `--items` name (the other commands find the items file
the batch recorded). What is said of tool uses, stages, `ITEM_strict` and the
citation of Thomas & Harden concerns the thematic synthesis profile.

### One paper

    methodtrace run transparency paper.pdf hits.csv --sentences sentences.csv

Output folders are made if they do not exist. `hits.csv` has one row per
hit; the columns `tool_version` and `profile_version` say which versions
made it (`methodtrace --version` prints the tool version). `sentences.csv` has every sentence read
from the PDF, so you can check the reading.

The same command reads JATS XML (files ending in .xml or .nxml):

    methodtrace run transparency paper.nxml hits.csv

XML has no page numbers, so the page column is empty. Headings inside a
structured abstract do not count as the Methods part.

Citations are found by name ("Thomas and Harden, 2008") and through the
reference list: in papers with numbered references ("[37]" or a
superscript), a citation of the number of Thomas & Harden (2008) counts
as a citation of it; in author-year XML papers, a citation that links to
that entry of the reference list counts too, however it is written.
Author-year PDFs are searched by name only, unless
`pdf_reading: {link_citations: true}` is set (see below). Hits in figures
cited from the Methods ("see Figure 1") are kept too.

### Many papers

Run many papers at once (files or folders; `--recursive` also reads
subfolders):

    methodtrace batch transparency papers/ --out results/

With `--jobs 4` four papers are read at a time, each in its own process
(the output is the same). More processes than the computer has cores do
not help, and each needs its own memory.

The output folder gets:

- `hits/PAPER_ID.csv`: the hits of each paper, as `run.py` writes them;
- `papers.csv`: one row per paper: input type, number of sentences,
  whether a Methods part was found, words in the Methods part, number of
  hits, versions, the items file used (`items_file`), and the error if the file could not be read (the batch
  goes on). For PDFs it also has columns on the reading: `reading`
  (ok / note), `reading_notes` (what was noted), and the numbers behind
  them (share of private-use or control characters, share of
  characters without a Unicode map, share of common words that lost
  joined letters such as "Th" or "fi", share
  of pages that are pictures without text, characters per page, signs
  before numbers that could not be read, tables
  found, tables whose grid could not be rebuilt, and doubtful tables:
  see `table_check` below);
- `reading_notes.csv`: a record of what went wrong in reading: files that
  could not be read, and PDFs with a number over its limit (no text
  layer, scanned pages, little text, garbled text, not in English;
  tables not rebuilt or doubtful, and signs not read, such as a minus
  before a number, only for profiles that read table cells).
  - Files that could not be read have no results. Say how many there
    are: the rates hold for the papers that were read.
  - The other papers are read and counted as usual. For rates there is
    no need to check them by hand: their errors are part of what the
    judged sample corrects (see [the map](#the-map-rates-corrections-and-co-occurrence)).
    Do not correct the results of these papers alone, and leave papers
    out only by a rule that does not depend on the results, such as the
    language.
  - A PDF that is not in this list can still be read badly. The checks
    find files without usable text, not errors of layout. The limits
    are tuning numbers, not measured error rates;
- `paper_items.csv`: one row per paper, item and mode, with `found`
  (yes / no) and the evidence sentences (with part and section), so a
  person can check each result. With `--supplements`, also
  `in_supplement` and `supplement_evidence` (see below);
- `paper_item_table.csv`: one row per paper and one column per item, 1
  (found) or 0 (not found); empty if the paper could not be read. Tool
  items have a second column `ITEM_strict` that counts only a use stated
  in the same sentence.
- `item_accuracy.csv`: sensitivity (Se), specificity (Sp) and positive
  predictive value (PPV) of each item with 95% intervals, when
  `--accuracy RESULTS.csv` (the output of `methodtrace compare` on an
  evaluation sample) is given; without it they are empty. The items
  marked `person_decides` in the items file (the tool shows the
  evidence, a person decides) are marked here too.
  `--accuracy` cannot be used with `--all-parts` (the error was measured
  on the parts the profile reads, include_parts, only). Use an empty output folder: a `hits/` folder with
  files of other papers is refused, since compare would read them.
- `values.csv` (when the profile has `values`): numbers taken out of
  the papers, one row per value, for your own analyses (the tool does
  no statistics). Each entry in the profile's `values` names a value
  (`name`), how it is written (`pattern` or `phrases`, e.g. I², I2,
  I-squared), the parts to read (`parts`; default all but the
  references) or to leave out (`not_parts`), the words allowed between the name and the number
  (`window`, 4) and whether "75,3" is a decimal (`decimal_comma`;
  without it, "1,234" is read as 1234). In the text, a value is the
  first number after the name in the same clause ("I2 = 75%", "I2 of 80%"), with an interval right after it
  ("(95% CI 60-85)", "; 95% CI 20-70") as lower and upper; "from 0% to
  85%" is a range. Numbered citations ("I2 statistic [27]") and interval
  levels ("95% CI") are not values. In tables, a body cell gives a
  value when its column heading, row label or own text has the name.
  Each row has the value, lower, upper, unit, `relation` (a sign
  written before the number: "I2 > 50%" is a cut-off or bound, not an
  estimate; words are given as the sign they stand for: "greater than"
  >, "at least" >=, "no more than" <=, "approximately" ~; their words
  do not count in `window`), the text as written, source (text / table), page, part,
  section, the sentence (or the cell as "row label | heading: text")
  with the value's offsets, and for tables the table, caption, row,
  column, row group and row label. Which analysis a value belongs to is not
  guessed: use these columns as clues. `run.py --values FILE` does the
  same for one paper. No bundled profile has values.
- `tables.csv` (with `--tables`): one row per table cell of every
  paper: table label, page, row, column, spans, role (`header`, `body`,
  `note`), the column heading (header cells over the column, joined
  with " / "), the row group (the names the row stands under: "Sex" for the
  indented "Male"; a clue, since not every table shows where a group ends), the
  row label (the first-column cell of the row; when it
  is empty and two or more other cells are not, that of the row above,
  unless that row is a label alone), the
  cell text and the caption. Nothing in it is judged or counted: it is
  for your own analyses (for example values such as I² taken from a
  results table). XML tables come with their cells; PDF tables are
  rebuilt from the positions of their text (see below). By default
  only tables with a caption ("Table 2 ...") on their page or between
  rules (below) are found. The column `table_check` (also in
  values.csv) says why a PDF table should be looked at by hand, such as
  wide spaces inside its cells (columns not separated?); it is empty for
  the others. It is a hint, not a guarantee: three quarters of the
  wrongly read tables have no mark (docs/pdf_vs_xml.md).
  `run.py --tables CELLS.csv` does the same for one paper.

  How well PDF tables are rebuilt was compared with the XML of the same
  papers, on 2000 research articles that no rule was written with
  (docs/pdf_vs_xml.md): 99% of the tables were found; of the XML body
  cells in them, 96% have a PDF cell with the same text and 84% also have
  the same column heading and row label. A few papers lose signs (minus,
  less than) in their table cells; check values taken from a
  PDF against the PDF. Tables whose text is a picture are not read.

  How tables are matched is set in the profile with `table_text`.
  `rows` (the default, used by every bundled profile) reads a table row by
  row (XML) or line by line (PDF). `cells` matches one unit per body
  cell, "row label | column heading: cell" ("Pain | I2: 30%"), so an
  item named in the row label or the heading and its value in the
  cell are seen together; the PDF units come from the rebuilt cells
  above. Header rows and notes are units of their own, and a
  first-column cell is a unit only when the rest of its row is empty
  (a group row). The thematic synthesis and transparency profiles do
  not count hits in tables; the GRADE-CERQual profile reads the tables
  of the whole paper (the Summary of Qualitative Findings and the
  Evidence Profile), and the target trial emulation profile counts
  hits in tables cited from the Methods (`include_cited_floats:
  [figure, table]`). Hits
  have the columns `table`, `row` and `col`: the table's label and,
  for a cell, its row and column (with `rows`, the row of an XML table
  and no column; a PDF table's lines give the table only). They are
  empty for sentences in the text. An XML table without a label is
  named "Table (no label: SECTION)" after the section it stands in,
  numbered from the second one in a paper ("Table (no label 2:
  SECTION)"); the same name is used in tables.csv and values.csv.

  PDF tables without a caption on their page (the part of a long
  table carried over to the next page, or a table set between thin
  rules) are found too, unless the profile says
  `pdf_reading: {captionless_tables: false}`. At least three lines
  between two or more horizontal rules (each at least 30% of the width
  of the page's text) that are mostly not prose, with at least two
  columns and two body rows, are taken as a table; numbered reference
  lists, boxes and two columns of running text are not. A first line
  starting with "Table N" is its label; else, at the top of a page
  right after a table, it is labelled "Table N (continued)"; otherwise
  "Table (no caption, page N)". When its caption stands under its last
  part on a later page, it gets that caption. Page 1 is never searched.
  With the option off, only the part of a table continued at the top of
  the next page is found (between rules, or in letters smaller than the
  running text).

### Supplementary files

Some items are reported only in a
supplementary file: a PRISMA checklist given as a file while the text
does not name PRISMA, or a tool named only in a protocol. Give the batch a folder with one
subfolder per paper, named by the paper id, holding its supplementary
files (a folder from `corpus/fetch_aws.py` works as it is; the
article's own files in it are left out):

    methodtrace batch thematic_synthesis papers/ --out results/ --supplements supplements/

Each file is searched with the profile (all of it: a supplement has no
Methods part). The results are a flag for a person, not a count: an
item found only in a supplement is still `found` = no and 0 in
`paper_item_table.csv` (such an
item is not reported in the paper, as other text outside the Methods).
The exceptions are the items with `supplements: true` in the items
file: PRISMA and ENTREQ in the thematic synthesis profile, and the
concern and confidence levels and the two tables (Summary of
Qualitative Findings, Evidence Profile) in the GRADE-CERQual profile.
For these, a supplement hit counts as `found` and in the table when
its sentence matches the profile entry's `supplement_pattern`: a
PRISMA checklist or flow diagram, or an ENTREQ checklist, given as a
supplement counts as reported (for CERQual, every match in a
supplement counts: an Evidence Profile given as a file). For PRISMA
and ENTREQ only the checklist or
diagram itself counts: a sentence that is its title or caption ("S1
Table. PRISMA 2009 Checklist", "Figure S1 PRISMA flow diagram") or the
source line printed under the checklist ("From: Moher D, ..."), as set
by `supplement_pattern` in the profile; a supplement that only names
PRISMA, or points to the paper's own flow diagram, does not count;
the same for an ENTREQ checklist title ("S1 Table - ENTREQ
Checklist") against a protocol's plan or a reference to the ENTREQ
paper.
`supplement_hits/` has a column `supplement_cue` (yes / no) for this. Without `--supplements`,
these items are judged on the text alone.

- `paper_items.csv`: `in_supplement` (yes / no; empty when the paper
  has no supplement folder) and `supplement_evidence` (the sentences,
  with the file name);
- `supplement_hits/PAPER_ID.csv`: the hits in the supplements, with
  the file name in `file` and part `supplement`;
- `papers.csv`: `supplement_files` (files read),
  `supplement_sentences`, and `supplement_not_read` (each file not
  read, with the reason).

Read: .docx, .pptx, .ppsx, .xlsx, .pdf and .txt (Python only), and
.doc, .xls, .ppt, .pps, .rtf, .odt when LibreOffice is installed (run as a
separate program; it is not part of MethodTrace). Not read: images
(OCR is not done), other file types, and peer review files (BMJ
reviewer comments), which are left out. Expect many flags that are
not reports of the item: reporting checklists quote their own item
wording ("e.g. line by line coding"), and supplements often hold the
tables of the included studies and the search strategies. Read the
evidence before using a flag.

### PDF reading options

The profile key `pdf_reading` changes how PDFs are read.
`captionless_tables` (under "Many papers" above) and `heading_numbers`
are on by default; the others are off by default and in every bundled
profile, because they did not make the results better on the PDF check
sets.

For numbered PDF headings ("2.1 Search strategy") the tool chooses, for
the whole paper at once, the longest chain of numbered lines whose
numbers follow each other (a skipped number costs a little), so a
numbered list in the text does not throw the count off. In a paper
without such a chain, and in every paper with
`pdf_reading: {heading_numbers: false}`, the headings are taken line by
line: a number must follow the one before.

The running text of a PDF page is read in the order pdfium gives,
which is usually right. With `pdf_reading: {reading_order: true}`, the
tool orders it by recursive XY-cut instead: a page is cut down at the
gap between columns (left column first) and, where no such gap runs
through, across at a gap between rows of lines (preferring one next
to a line across the page, such as a title over two columns); the
header and footer bands stay where pdfium put them. This helps PDFs
whose text is stored out of order. On the PDF check sets it did not
make the results better: pdfium's order was already right, and pages
whose layout is ambiguous (a reference list set under both columns,
sidebars on page 1) can come out worse.

Raised digits in a PDF (superscripts) are plain digits in pdfium's
text, so "I²" reads "I2" and a citation "statistic ³²" reads
"statistic 32". With `pdf_reading: {superscripts: true}` the tool
finds them by their character boxes (raised and smaller than the
letters of the line) and writes them as superscript digits: a value
pattern can then name "I²", a superscript citation is not taken as a
value, and a superscript citation after a full stop ends the sentence.
Item patterns and numbered citations still see plain digits, and the
sentence column of hits.csv has plain digits (the sentence file and
values.csv keep the superscripts). Greek letters (κ, μ, χ) come out
right in the check-set PDFs; a few TeX maths fonts without a Unicode
map give wrong characters, which cannot be mended from the text layer.

Many publisher PDFs link each citation in the text ("[12]", "Smith et
al., 2010") to its entry in the reference list. With
`pdf_reading: {link_citations: true}` the tool reads these links: in a
numbered list, a linked number counts as a citation of that entry even
where the number patterns cannot see it ("guideline 3 and", spaced
superscripts "14 16"); in an author-year list, a link whose
destination points at an entry gives that entry, so a citation
written in any form is found through the item's `reference_pattern`
(rule `pdf_link:...`). A paper's links are used only if at least 80%
of them agree with their own text (the number in the destination's
name, or the first author and year of the entry); otherwise the paper
is read as without links. On the PDF check sets it changed no paper x item cell.

### Which hits count for an item

The items and the hits that count for each are in the profile's items
file (`match`; `annotation/items_transparency.yaml` for the default
profile, `annotation/items_ts.yaml` for thematic synthesis; `--items`
takes another file or a bundled name such as `items_tte`; an items file that
does not fit the profile is refused). An item is found if at least
one hit matches it and is not marked as a possible negation. This is the
rule used to compare the tool with the reference standard
(`methodtrace compare` uses the same code, `src/judge.py`), so the
measured error of each item applies to this table. Items without a
`match` (draft items) are left to a person and are not in the table. A
`match` can also name `parts` (`parts: [results]`): then only hits from
those parts of the paper count, so an analysis planned in the Methods
and one carried out in the Results can be two items (the profile's
`include_parts` must keep those parts). A PDF and an XML of the same paper get the same id: run them
in separate batches.

### Read the results in a browser

Read the results closely in a browser: write the batch output as one
JSON file, or as one HTML page with the viewer and the data inside it
(it opens by double-click; nothing is uploaded). The items file is the
one the batch recorded (or `--items`, above):

    methodtrace export results/ --out review.json --html review.html

The viewer (`viewer/index.html`, one file, no libraries) shows, by paper
or by item, the tool's judgement, the item's definition, and the
sentences behind it with the matched words marked and the sentences
before and after. Rows not counted because a negation was suspected are
shown apart. A person can record a check (agree, disagree, unsure, a
note) for each paper and item; checks stay in that browser and are
exported as CSV. `viewer/index.html` also opens a JSON file written with
`--out`. When the batch folder has `values.csv`, each paper's values
are in the JSON too, and the viewer shows them in a table under the
items ("values taken out"). The JSON (format `methodtrace-review`,
`schema_version` 3; 1 and 2 had tiers in place of Se, Sp and PPV) is
described in `src/export_json.py`; other programs can read it too. Both
files hold sentences from the papers: share them only as the papers'
licences allow.

### The text of the papers for other programs

    methodtrace parse paper.pdf --out paper.json
    methodtrace parse papers/ --out parsed/ --parts methods,tables --format md --jobs 4

`parse` writes the text of each paper by part and section, with its
tables, as JSON or as Markdown (from version 0.5.0). It needs no profile
and judges nothing. For a PDF the JSON also says where each table and figure
stands on its page, so that a program that looks at pictures can cut them out.
Every sentence has an id (`s41`), so that a program can check whether the
evidence that an LLM gives is in the paper. A paper without a Methods part
is named on the screen, and its file says so (`methods_found`), instead of
an empty text that looks like "nothing reported". The output is the text
of the papers: whether you may share it or send it to a service depends on
the licence of each paper. The fields, and how to use the answers of an
LLM or another tool:
[docs/parsed_papers.md](https://github.com/jdaeyun/method-trace/blob/main/docs/parsed_papers.md).

### The map: rates, corrections and co-occurrence

Make the map from a paper x item table: reporting rates (overall and by
group), rates corrected for the tool's error, and how often
items are reported together (the formulas and their assumptions:
[docs/statistics.md](https://github.com/jdaeyun/method-trace/blob/main/docs/statistics.md)):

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
[docs/parsed_papers.md](https://github.com/jdaeyun/method-trace/blob/main/docs/parsed_papers.md).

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
  phi (widths by sample size: docs/statistics.md). Below 10 judged papers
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
variance (ours, not part of PPI++; see docs/statistics.md). In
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

### Make a reference standard and compare

Make a workbook to record the reference standard by hand (one row per
paper and item of an items file; by default
`annotation/items_transparency.yaml`):

    methodtrace workbook annotation_data/standard.xlsx paper1.pdf paper2.pdf

For the default profile leave out `--items`; for the others give
`--items items_ts`, `--items items_cerqual` or `--items items_tte`
(and the same `--items` to `upgrade-workbook`; `compare` takes the one
the batch recorded when given `--papers`).

#### Judge a random sample of a batch run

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

#### Keep, compare and move workbooks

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

## Evaluation

The tool is judged item by item, not as a whole: what matters is how
often each item's 1 / 0 agrees with a person who read the paper.

- **Reference standard.** A person reads each paper in the sample and
  records, for every item, whether the Methods report it (a workbook
  made by `methodtrace workbook`, one row per paper and item, with the
  evidence). For tool items the person also records where the use was
  given (`stated` or `context`) and does not guess a use the paper does
  not give. The tool is frozen before the comparison.
- **Measures.** For each item: sensitivity (Se, recall), specificity
  (Sp) and positive predictive value (PPV, precision), with
  `methodtrace compare`. Disagreements are listed one by one, with the
  evidence sentences, so each can be traced to its cause.
- **No cut-offs.** Se, Sp and PPV are given for every item with 95%
  intervals (`item_accuracy.csv`), and no item is passed or failed by
  them: whether an item's 1 / 0 may be used for single papers depends on
  the use. A few items are always decided by a person
  (`person_decides`): the tool only shows the evidence.
- **Correction.** The rates of a map can be corrected with a random
  sample of the mapped papers judged by a person (PPI++), which does not
  rest on the tool being accurate. Without such a sample they can be corrected for
  the measured Se and Sp (Rogan-Gladen). Details under "The map" above.
- **Tuning and evaluation papers are kept apart.** The transparency
  rules were developed on a sample of 1000 open access papers of 2023
  (labels made for another tool, rtransparency, whose definitions differ
  from ours in places), so the numbers on those papers are optimistic. The evaluation is on a
  blind sample of 2025 papers, being labelled now: the tool is not run on
  them before the labels are complete. The results will be published with
  that evaluation; until then no accuracy is claimed. The thematic synthesis rules were written
  on 145 annotated papers from 2010-2020 (two rounds with a frozen tool,
  after which the rules were revised on those papers too), so there is no
  accuracy to report for them either.
- **PDF reading is compared with XML.** Papers in PubMed Central's
  open access subset come as both XML (with tagged sections) and PDF. On
  such papers the XML stands in for the answer: the PDF reader's text, parts and sentences are compared with the
  XML reader's (`evaluation/structure_vs_xml.py`), the PDF rules are
  changed where they disagree. This was done on qualitative evidence syntheses
  (thematic synthesis), studies that emulate a target trial, and a
  sample of 1000 open access papers of 2023 in PubMed Central. How well
  the PDF reader agrees with the XML on 2600 other papers of 2016 to 2025
  (text, parts, headings, table cells and the transparency items):
  [docs/pdf_vs_xml.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_vs_xml.md).
  GROBID and Docling on 200 of these papers, and which tool suits which
  work: [docs/pdf_tools.md](https://github.com/jdaeyun/method-trace/blob/main/docs/pdf_tools.md).
  How well PDF reading works on PDFs of journals that are not in PubMed
  Central has not been measured.

To repeat the development checks on your own annotated papers, see
"Check a rule change on your check sets" below.

## Run from the repository

    python -m pip install -r requirements.txt

Tested with Python 3.9.25, 3.10.20, 3.11.18, 3.12.3 and 3.13.18 on Linux
(all tests pass), with the lowest versions in `requirements.txt` (PyYAML
6.0.1, openpyxl 3.1.0, pypdfium2 5.0.0, pypdf 5.0.0) and with current ones. pypdfium2
4.x is not supported (it marks hyphens at line ends differently). To
repeat our development runs exactly, install the versions in
`requirements-lock.txt` instead.

Run the tests:

    python tests/run_all.py

`run_all.py` runs every `tests/test_*.py` file (each can also be run on
its own). `test_consistency.py` checks that every `match` in
each `annotation/items*.yaml` names an item or use that is in its profile.
GitHub Actions runs the same tests on every pull request (Python
3.9-3.13, the exact and the lowest dependency versions, and the
installed command on Linux and Windows; macOS on main).

Search a text file with one sentence per line:

    python src/matcher.py config/profiles/thematic_synthesis.yaml sentences.txt hits.csv

The test sentences were written by us. The test PDF and the test XML are
made-up papers, made when the tests run. Please do not add papers, or text
copied from papers, to this repository.

### Check a rule change on your check sets

`evaluation/` repeats the checks used to develop the rules: run the tool
on every check set, compare the annotated sets with their workbooks, and
list what changed between two runs. Copy `evaluation/sets.example.yaml`
next to your papers and workbooks (outside the repository) and fill in
the paths; then:

    python evaluation/run_sets.py my_sets.yaml --out runs/before
    (change a rule)
    python evaluation/run_sets.py my_sets.yaml --out runs/after
    python evaluation/diff_runs.py runs/before runs/after --rows
    python evaluation/pdf_vs_xml.py runs/after my_sets.yaml

A set may name a `supplements` folder (one folder per paper id, as for
`batch --supplements`): the batch then reads the supplements, and
compare.py counts the supplement hits of items with `supplements:
true` (a PRISMA or ENTREQ checklist or a PRISMA flow diagram given as
a file), as the reference standard does.
`run_sets.py` writes, for each set, the batch output and (for annotated
sets) compare.py's results and disagreements, plus `summary.csv` and
`run_info.json` (versions, git commit, the sets file and its SHA-256).
`diff_runs.py` lists every paper x item cell that changed, with the
disagreement with the reference standard before and after (FP, FN, "-"
for agreement), and with `--rows` the hit rows whose use, use basis or
negation changed. Keep a change only if it removes errors on the
annotated sets and the changes on unannotated sets read as correct.


### Build a corpus

The scripts that draw a sample from OpenAlex, download the papers and
screen them are described in
[docs/corpus.md](https://github.com/jdaeyun/method-trace/blob/main/docs/corpus.md).

## How it is built

[docs/architecture](https://github.com/jdaeyun/method-trace/blob/main/docs/architecture/README.md) describes the code:
the pipeline from a paper to the map, every module, the decisions on
what counts, and the known limits.

## How to cite

Cite the version you used. `CITATION.cff` has the citation data (GitHub
shows it as "Cite this repository"). Each GitHub release is archived on
Zenodo with its own DOI; the DOI
[10.5281/zenodo.25194295](https://doi.org/10.5281/zenodo.25194295)
stands for all versions and leads to the newest. To cite one version,
use the DOI of that version on its Zenodo page. Results depend on the tool version and on the
profile version, which every output row records (`tool_version`,
`profile_version`): report both.

## License

MIT
