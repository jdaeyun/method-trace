# Read papers and find items: run and batch

How to run the rules on papers, what the output files hold, and how to look at
the results. The next step, rates over many papers: [rates.md](rates.md).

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

## One paper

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
`pdf_reading: {link_citations: true}` is set ([pdf_reading.md](pdf_reading.md#options)). Hits in figures
cited from the Methods ("see Figure 1") are kept too.

## Many papers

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
  see `table_check` in
  [tables.md](tables.md#table-cells-tablescsv));
  It also has the paper's `title`, `doi`, `year` and `journal`, and `same_as`
  ([below](#title-doi-year-and-papers-that-are-there-twice));
- `reading_notes.csv`: a record of what went wrong in reading: files that
  could not be read, and PDFs with a number over its limit (no text
  layer, scanned pages, little text, garbled text, not in English;
  tables not rebuilt or doubtful, and signs not read, such as a minus
  before a number, only for profiles that read table cells).
  - Files that could not be read have no results. Say how many there
    are: the rates hold for the papers that were read.
  - The other papers are read and counted as usual. For rates there is
    no need to check them by hand: their errors are part of what the
    judged sample corrects (see [rates.md](rates.md)).
    Do not correct the results of these papers alone, and leave papers
    out only by a rule that does not depend on the results, such as the
    language.
  - A PDF that is not in this list can still be read badly. The checks
    find files without usable text, not errors of layout. The limits
    are tuning numbers, not measured error rates;
- `paper_items.csv`: one row per paper, item and mode, with `found`
  (yes / no) and the evidence sentences (with part and section), so a
  person can check each result. With `--supplements`, also
  `in_supplement` and `supplement_evidence`
  ([below](#supplementary-files));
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
- `values.csv` (when the profile has `values`): numbers taken out of the
  papers, one row per value ([tables.md](tables.md#values-valuescsv)). No bundled profile has values.
- `paper_values.csv` (when an entry of `values` has `per_paper`): one number per paper
  ([tables.md](tables.md#one-number-per-paper-paper_valuescsv)).
- `batch_run.json`: the options, the versions and the SHA-256 of the profile and the
  items file, [for a supplement](rates.md#what-to-report-about-the-run). The SHA-256 of each paper is in `papers.csv`.
- `tables.csv` (with `--tables`): one row per table cell of every paper
  ([tables.md](tables.md)).

### Title, DOI, year, and papers that are there twice

| Column of `papers.csv` | From XML | From PDF |
|---|---|---|
| `doi` | yes | when it is clear which DOI is that of the paper |
| `title`, `journal` | yes | empty |
| `year` | the year in which the article first appeared: the earliest of its publication dates | empty |

- **To compare years or journals of XML papers**, give this file to `map`:
  `--papers results/papers.csv --by year`.
- **For PDFs**, use the DOI to look up the rest: `corpus/add_details.py` does it
  [with OpenAlex](corpus.md#look-up-the-year-and-journal-of-pdfs) (the `methodtrace` command itself does not go online). It is taken from the file's description or the first
  two pages. It stays empty when several DOIs stand there and none of them is clearly the paper's
  own, as in a letter on another paper.
- The year can differ from that of a citation: an article that was online in 2023 and in
  an issue of 2024 has 2023.

**The same paper twice** counts twice in every rate, and can be drawn twice for judging. When two
files are the same, or have the same DOI (such as the PDF and the XML of a paper under different names),
`batch`, `parse`, `workbook`, `annotate` and `map` say so. `same_as` names the first of the
two. No paper is left out for it: remove one of the two files, and run the batch again. Not
noticed are a copy that differs as a file and has no DOI in `papers.csv`, and a preprint beside its
published article: they have different DOIs.

## Supplementary files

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

## Read the results in a browser

Read the results closely in a browser: write the batch output as one
JSON file, or as one HTML page with the viewer and the data inside it
(it opens by double-click; nothing is uploaded). The items file is the
one the batch recorded (or `--items`;
[profiles.md](profiles.md#which-items-file-a-command-uses)):

    methodtrace export results/ --out review.json --html review.html

The viewer (`viewer/index.html`) shows, by paper
or by item, the tool's judgement, the item's definition, and the
sentences behind it with the matched words marked and the sentences
before and after. Rows not counted because a negation was suspected are
shown apart. A person can record a check (agree, disagree, unsure, a
note) for each paper and item; checks stay in that browser and are
exported as CSV. They are notes for reading, made after seeing the tool's
result: no command reads them, and they are no measure of the tool's
accuracy. For that, judge a sample without seeing the results
([rates.md](rates.md#judge-a-random-sample)). `viewer/index.html` also opens a JSON file written with
`--out`. When the batch folder has `values.csv`, each paper's values
are in the JSON too, and the viewer shows them in a table under the
items ("values taken out"). The JSON (format `methodtrace-review`, `schema_version` 5) is
described in `src/export_json.py`; other programs can read it too. Both
files hold sentences from the papers: share them only as the papers'
licences allow.

### See the evidence in the PDF

For papers read from PDFs, the page can be shown beside the evidence:

1. Choose the folder with the PDFs (button at the top, or drop the PDFs on
   the page). They are read in the browser and not uploaded.
2. "Show in the PDF" at a sentence goes to its page, with the sentence
   marked. Pale marks are the other evidence sentences of the paper; a click
   on one goes to its evidence. "Read the PDF" opens the paper at its first
   page, also when nothing was found.

The page file does not hold the PDFs, only where the sentences stand in
them. **Someone else** who gets the file sees the same with their own copies
of the PDFs, whatever their names: they are found by their SHA-256. A PDF
with the right name but other contents (another version, or one with the
date of the download printed on it) is shown with a warning, since the marks
may be in the wrong place.

The places are looked for when `export` runs, in the PDFs the batch read. If
they have moved, or `export` runs in another folder, say where they are:

    methodtrace export results/ --html review.html --pdfs papers/

A sentence that is not found again on its page is shown without a mark (and
the page says so), as is text that is in the PDF but outside the visible
page. The browser forgets the folder when the page is closed. Papers read
from XML have no pages to show. Chinese, Japanese or Korean text can be
missing on the page shown when the PDF does not hold its fonts; "New tab"
opens the PDF in the browser's own reader. The pages are drawn with
[PDF.js](https://mozilla.github.io/pdf.js/) (Apache License 2.0), which
makes the HTML file about 1.4 MB larger. The viewer is tested in Chromium
(Chrome, Edge), Firefox and WebKit, the engine of Safari; not in Safari
itself.

### Compare the tables with the PDF

PDF tables are rebuilt from the places of their text, and some are read
wrong. Before you use the numbers or the texts of a table, compare it with
the page:

    methodtrace batch transparency papers/ --tables --out results/
    methodtrace export results/ --html review.html --tables

The viewer then has a tab "Tables": each table as the tool read it, and with
"Show in the PDF" the page beside it, with the table framed. Point at a cell
to see which column heading, row group and row label it was given. "↻" turns
the pages for tables printed sideways. "Show" cuts the list
down to one level of [`table_level`](tables.md#table-cells-tablescsv): begin with the doubtful
tables, go on with the ordinary ones, and look at a sample of the clear ones. The
list on the left then counts the tables of this level. Do not stop after the doubtful ones: in our comparison with XML only 33% of the tables with a wrong grid
had such a mark
([pdf_vs_xml.md](pdf_vs_xml.md#compared-with-earlier-releases)).

"Usable" and "needs correction", with a note, are for your own use of the
tables. "Export table checks (CSV)" writes them with the table's name, page
and place and its level, the columns `paper_id`, `table`, `page`, `left`, `top`, `right`
and `bottom` of [tables.csv](tables.md), so the tables to leave out or to
correct can be found there. The tool does not change a table for them.

A table that goes on on another page has an entry for each page. Tables read
from XML are shown too, without a page. Tables whose text is a picture have
no cells and are not listed. The file gets larger with the tables (about 0.1
MB a paper), so for many papers export a part of them.
