# MethodTrace and other PDF readers

How well MethodTrace, [GROBID](https://github.com/grobidOrg/grobid),
[Docling](https://github.com/docling-project/docling) and
[PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm) read the PDFs of 200
research articles, measured against the XML of the same papers. The tools
are made for different work, and only what they share is compared here:
running text, headings and tables.

**Which one for what**, from the results below:

- **MethodTrace**: many papers on an ordinary computer without a GPU, when
  the text, the headings, the tables and the parts of the paper (Methods,
  Results, ...) matter. It is the fastest of the four and finds the most headings, but
  it also shows some that are none: 82% of its headings are headings in
  the XML too, as of Docling's and PyMuPDF4LLM's, against 88% of GROBID's. Of the four it found
  the most table cells, kept the grid of the most tables, and more often gave
  the cells the right column heading and row label than Docling. It is
  written for research articles and has not been measured on other
  documents. For papers that are not in
  PubMed Central, Docling is the better choice when the headings and the structure must be right
  ([measured on arXiv papers](pdf_tools_arxiv.md)).
- **Docling**: scanned PDFs (it has OCR), other file formats such as Word
  and slides, and documents that are not research articles. **That is
  what it is made for and is not compared here.** On these papers
  it found as many tables as MethodTrace (a little more, within the
  uncertainty), and its headings were right as often. It kept the grid of fewer
  tables (74% against 81%); about half of that difference is from the few
  tables printed sideways, and without them it is within the uncertainty of
  200 papers.
- **PyMuPDF4LLM**: Markdown for language models, with less waiting than
  Docling: about 4 seconds a paper without a GPU. It also reads other
  formats and, with Tesseract, scanned pages. **That is not compared here.**
  On these papers it found as many tables as MethodTrace and Docling, and
  90% of the cells (MethodTrace 96%), and kept the grid of fewer tables
  than MethodTrace (71% against 81%). Its output does not say which cells are headings. Its licence is
  the AGPL 3.0 (PyMuPDF, which it needs: AGPL 3.0 or commercial), and the package with its
  layout model names none; check this before you build on it.
- **GROBID**: references and bibliographic data. **That is its main work
  and is not compared here**: MethodTrace does not split references into
  authors, title and year at all. Its headings were the most often right;
  tables are a side matter for it.

**What the numbers do not say.** The measures and the XML reader are
MethodTrace's own, and its rules were written with comparisons of this
kind, on other papers from the same source. That may favour MethodTrace,
though the outputs were made alike with care (below). Each tool was run in
one version with its default models, without a GPU. The parts of a paper
are not compared, because the others do not name them. The XML is not a
perfect answer ([PDF reading against the XML](pdf_vs_xml.md)).

## Results

Percentages with 95% intervals:

| measure | MethodTrace | GROBID | Docling | PyMuPDF4LLM | Plain text |
|---|---|---|---|---|---|
| text_found | 99.6 (99.6 to 99.7) | 98.9 (98.6 to 99.1) | 99.6 (99.5 to 99.7) | 99.6 (99.5 to 99.7) | 99.6 (99.5 to 99.7) |
| text_in_xml | 95.4 (94.9 to 95.8) | 98.7 (98.4 to 99.0) | 95.0 (94.5 to 95.4) | 95.2 (94.7 to 95.6) | 93.3 (92.8 to 93.8) |
| in_order | 98.8 (98.5 to 99.0) | 97.8 (97.3 to 98.2) | 98.8 (98.5 to 99.0) | 97.9 (97.5 to 98.3) | 98.7 (98.4 to 98.9) |
| headings_found | 95.0 (93.4 to 96.2) | 80.4 (78.0 to 82.6) | 82.1 (77.1 to 86.2) | 79.6 (74.5 to 83.9) | 0.0 (0.0 to 2.4) |
| headings_right | 87.9 (85.4 to 90.0) | 92.1 (89.9 to 93.8) | 88.0 (85.9 to 89.9) | 87.1 (83.9 to 89.7) | - |
| headings_right_all | 81.8 (79.5 to 83.9) | 88.2 (85.4 to 90.4) | 82.1 (80.2 to 83.9) | 81.7 (78.5 to 84.4) | - |
| tables_found | 95.8 (91.2 to 98.1) | 66.6 (58.4 to 73.8) | 97.8 (95.6 to 98.9) | 97.9 (95.4 to 99.1) | 0.0 (0.0 to 3.3) |
| tables_right | 93.8 (90.1 to 96.2) | 95.0 (90.7 to 97.3) | 92.8 (88.7 to 95.5) | 93.1 (89.4 to 95.7) | - |
| cells_found | 96.1 (94.0 to 97.5) | 47.3 (39.3 to 55.4) | 84.8 (77.1 to 90.2) | 90.2 (86.4 to 93.0) | 0.0 (0.0 to 3.3) |
| cells_found_signs | 95.9 (93.8 to 97.3) | 47.1 (39.1 to 55.2) | 84.1 (76.3 to 89.7) | 88.9 (84.6 to 92.2) | 0.0 (0.0 to 3.3) |
| cells_right | 93.8 (90.6 to 95.9) | 79.9 (74.8 to 84.2) | 87.4 (81.1 to 91.8) | 85.3 (80.9 to 88.9) | - |
| cells_placed | 83.1 (75.9 to 88.5) | - | 65.3 (55.6 to 73.9) | - | - |
| grid_right | 81.2 (75.2 to 86.1) | 30.9 (24.4 to 38.3) | 73.5 (67.0 to 79.1) | 70.9 (64.7 to 76.4) | 0.0 (0.0 to 3.3) |

Difference from MethodTrace on the same papers, in points:

| measure | GROBID | Docling | PyMuPDF4LLM | Plain text |
|---|---|---|---|---|
| text_found | -0.8 (-1.0 to -0.6) | +0.0 (-0.0 to +0.0) | -0.0 (-0.1 to +0.0) | -0.0 (-0.0 to +0.0) |
| text_in_xml | +3.3 (+3.0 to +3.7) | -0.4 (-0.7 to -0.0) | -0.2 (-0.6 to +0.2) | -2.1 (-2.4 to -1.7) |
| in_order | -0.9 (-1.4 to -0.5) | +0.0 (-0.2 to +0.2) | -0.8 (-1.1 to -0.5) | -0.0 (-0.2 to +0.1) |
| headings_found | -14.6 (-16.6 to -12.6) | -12.9 (-16.9 to -9.0) | -15.4 (-19.6 to -11.2) | -95.0 (-96.4 to -93.6) |
| headings_right | +4.2 (+2.3 to +6.1) | +0.2 (-1.7 to +2.0) | -0.8 (-3.6 to +2.0) | - |
| headings_right_all | +6.3 (+4.9 to +7.8) | +0.3 (-1.8 to +2.4) | -0.2 (-2.9 to +2.6) | - |
| tables_found | -29.3 (-37.6 to -20.9) | +1.9 (-1.8 to +5.7) | +2.1 (-1.4 to +5.6) | -95.8 (-99.1 to -92.6) |
| tables_right | +1.1 (-2.3 to +4.6) | -1.1 (-4.5 to +2.4) | -0.7 (-3.7 to +2.3) | - |
| cells_found | -48.8 (-57.3 to -40.2) | -11.3 (-17.7 to -4.8) | -5.9 (-8.9 to -2.9) | -96.1 (-97.8 to -94.4) |
| cells_found_signs | -48.9 (-57.4 to -40.3) | -11.8 (-18.4 to -5.2) | -7.0 (-10.4 to -3.5) | -95.9 (-97.6 to -94.2) |
| cells_right | -13.8 (-18.6 to -9.0) | -6.4 (-10.5 to -2.3) | -8.4 (-11.2 to -5.6) | - |
| cells_placed | - | -17.8 (-25.7 to -9.9) | - | - |
| grid_right | -50.3 (-57.7 to -43.0) | -7.7 (-14.3 to -1.2) | -10.3 (-16.6 to -4.0) | -81.2 (-86.7 to -75.8) |

"Plain text" is what pypdfium2 gives for each page, in the order of the
file, without any of MethodTrace's work. It is there to show what a tool
adds.

- text_found: running text of the XML found in the tool's text.
- text_in_xml: running text of the tool found in the XML. The rest is
  mostly page headers, licence lines and other text the XML lacks.
- in_order: pieces of text in the order of the XML.
- headings_found: headings of the XML that the tool has as headings.
- headings_right_all: headings of the tool that the XML has.
  headings_right: the same without those before the first and after the
  last right one, since the XML lacks headings of the title page such as
  "Abstract". This helps MethodTrace, Docling and PyMuPDF4LLM most (5 to 6
  points each; GROBID 4),
  and what is left out also holds real errors, such as authors' names and
  dates read as headings. So look at both.
- tables_found: numbered tables of the XML that a table of the tool
  belongs to; tables_right: tables of the tool that belong to one.
- cells_found: body cells of the XML with the same text in the tool's
  table. Digits are compared, spaces and signs are not, so "1.23" and
  "123" are the same; cells_found_signs: the same with the decimal point,
  minus, plus-minus and the signs for less and more kept.
- cells_right: body cells of the tool that the XML table has too, each
  counted once; cells of tables that are not in the XML count as wrong.
- cells_placed: cells found, with the same column heading and row label too.
- grid_right: tables in which at least 90% of the neighbouring cells of
  the XML are neighbours in the tool's table.

The text and heading measures are means over papers; the table measures are
over all cells or tables of the XML, those that end in "right" (but for
grid_right) over all of the tool. headings_right_all, tables_right,
cells_found_signs and cells_right were added after the results of the others
were seen; no other value changed. Whether numbers in the running text are read right
is not measured. PyMuPDF4LLM was added after the results of the others were
known, with the measures as they were. The exact definitions are in the docstring of
`evaluation/other_tools.py`. They differ from those of
[pdf_vs_xml.md](pdf_vs_xml.md) (tables are matched by their words, not by
their caption number, and a missed table counts in every table measure), so the
numbers for MethodTrace are not the same there.

**Tables printed sideways.** This was looked at after the results were
seen. 36 of the 447 tables, in 14
papers, are printed sideways. There Docling found 72% of the cells, PyMuPDF4LLM 82% and
MethodTrace 95%. In the other 411 tables the grid was right in 77% of
the tables for Docling and in 82% for MethodTrace (difference -4.4 points,
-11.0 to 2.3), and 88% and 96% of the cells were found (difference -8.5,
-16.0 to -1.0). So for upright tables the grids of these two are about equally good, as far
as 200 papers can tell. PyMuPDF4LLM kept the grid of 75% of the upright tables
(difference from MethodTrace -6.8, -13.2 to -0.5) and found 92% of their cells
(-4.4, -7.4 to -1.4).

## Time

Seconds per paper on the same computer (Intel Xeon 2.10 GHz, 4 cores, no
GPU), one paper after another with nothing else running, on 20 of the
papers (two per year, 13 pages on average). MethodTrace was timed with
release 0.3.0; 0.10.0 takes about as long as the releases between
([pdf_vs_xml.md](pdf_vs_xml.md#speed)):

| tool | cores | median | mean |
|---|---|---|---|
| MethodTrace (with its rules and checks) | 1 | 0.5 | 0.5 |
| GROBID (as a service) | up to 4 | 2.1 | 2.1 |
| PyMuPDF4LLM | up to 4 | 4.3 | 4.5 |
| Docling | 4 | 14.5 | 18.6 |

Starting the program is not counted. On one core Docling took 41 seconds per paper (mean of 6
papers; 18 seconds for the same papers on 4 cores). PyMuPDF4LLM was as fast
on one core as on four (3.6 and 3.7 seconds on the same 6 papers). With a GPU Docling is
faster; that was not measured.

## Data and method

- Papers: 200 of the 2000 research articles of
  [pdf_vs_xml.md](pdf_vs_xml.md), 20 per year from 2016 to 2025, drawn at
  random before any other tool had read them
  ([papers.txt](pdf_tools/papers.txt)). No rule of MethodTrace was
  written on them, but the new rules since 0.4.0 came after the
  results of the release before on them were known: 0.3.0 had found fewer
  cells (92%), and the grid of fewer tables was right (68%, Docling 73%).
- MethodTrace 0.10.0 (pypdfium2 5.16.1),
  GROBID 0.9.1 (official image with
  the CRF models, `processFulltextDocument`, no lookup of references
  online), Docling 2.159.2 (default layout and table models, OCR off, CPU),
  PyMuPDF4LLM 2.3 with PyMuPDF 2.3 (its layout model, OCR off, CPU, `to_json`),
  plain text with pypdfium2 5.16.0. All read all 200 papers without an
  error.
- `evaluation/other_tools.py` writes each output in one form and measures
  all with the same code. It was written and corrected on 60 other papers
  (for each tool before it read the 200) and
  not changed after any result of the 200 was seen, but for the four
  measures added later (above) and the count of grid_right: the parts of a table
  on one page are compared one by one since 0.6.0, which gives MethodTrace and
  Docling 0.3 points more each. The corrections took
  away disadvantages that came from the form alone. For the other tools:
  running text is compared by its letters alone, without spaces and
  digits; a table counts even if the
  tool missed its caption; a caption that Docling has as the first table
  row is taken out; the cells of Docling are put in the order of the rows; and a row in which Docling marks one cell as a column
  heading is a heading row. The first row of a table is a heading row in the Markdown of PyMuPDF4LLM,
  but only because the format needs one; its JSON marks none, so cells_placed is not
  measured for it. For all: headings_right leaves out the headings of the title page and the end
  (headings_right_all does not).
- Weights and intervals as in [pdf_vs_xml.md](pdf_vs_xml.md) (journals as
  units; a star marks papers as units). All values are in
  [summary.csv](pdf_tools/summary.csv).

      python evaluation/other_tools.py convert docling JSON_FOLDER RUN_DOCLING
      python evaluation/other_tools.py compare SAMPLE.csv XML_RUN MethodTrace=RUN Docling=RUN_DOCLING --out REPORT
