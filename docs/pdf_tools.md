# MethodTrace and other PDF readers

How well MethodTrace, [GROBID](https://github.com/grobidOrg/grobid) and
[Docling](https://github.com/docling-project/docling) read the PDFs of 200
research articles, measured against the XML of the same papers. The tools
are made for different work, and only what they share is compared here:
running text, headings and tables.

**Which one for what**, from the results below:

- **MethodTrace**: many papers on an ordinary computer without a GPU, when
  the text, the headings and the parts of the paper (Methods, Results, ...)
  matter. It is the fastest of the three and finds the most headings, but
  it also shows the most that are none: 72% of its headings are headings in
  the XML too, against 82% of Docling's and 88% of GROBID's. It is
  written for research articles and has not been measured on other
  documents.
- **Docling**: when tables matter most and time does not. It kept the
  grid of slightly more tables than MethodTrace, but the difference is
  within the uncertainty of 200 papers, and it lost more cells; about half
  of that difference is from the few tables printed sideways. It also reads scanned pages (OCR), pictures and
  other file formats, which was not tested here.
- **GROBID**: references and bibliographic data. **That is its main work
  and is not compared here**: MethodTrace does not split references into
  authors, title and year at all. Its headings were the most often right;
  tables are a side matter for it.

**What the numbers do not say.** The measures and the XML reader are
MethodTrace's own, and its rules were written with comparisons of this
kind, on other papers from the same source. That may favour MethodTrace,
though the outputs were made alike with care (below). Each tool was run in
one version with its default models, without a GPU. The parts of a paper
are not compared, because the other two do not name them. The XML is not a
perfect answer ([PDF reading against the XML](pdf_vs_xml.md)).

## Results

Percentages with 95% intervals:

| measure | MethodTrace | GROBID | Docling | Plain text |
|---|---|---|---|---|
| text_found | 99.6 (99.5 to 99.7) | 98.9 (98.6 to 99.1) | 99.6 (99.5 to 99.7) | 99.6 (99.5 to 99.7) |
| text_in_xml | 95.5 (95.1 to 95.9) | 98.7 (98.4 to 99.0) | 95.0 (94.5 to 95.4) | 93.3 (92.8 to 93.8) |
| in_order | 98.7 (98.4 to 98.9) | 97.8 (97.3 to 98.2) | 98.8 (98.5 to 99.0) | 98.7 (98.4 to 98.9) |
| headings_found | 93.7 (92.0 to 95.1) | 80.4 (78.0 to 82.6) | 82.1 (77.1 to 86.1) | 0.0 (0.0 to 2.4) |
| headings_right | 81.1 (77.2 to 84.6) | 92.0 (89.8 to 93.8) | 88.0 (85.8 to 89.9) | - |
| headings_right_all | 72.0 (68.7 to 75.2) | 88.1 (85.3 to 90.3) | 82.1 (80.1 to 83.8) | - |
| tables_found | 95.4 (90.9 to 97.7) | 66.6 (58.4 to 73.8) | 97.8 (95.6 to 98.9) | 0.0 (0.0 to 3.3) |
| tables_right | 94.0 (90.5 to 96.3) | 95.0 (90.7 to 97.3) | 92.8 (88.7 to 95.5) | - |
| cells_found | 92.1 (88.7 to 94.5) | 47.3 (39.3 to 55.4) | 84.7 (77.0 to 90.1) | 0.0 (0.0 to 3.3) |
| cells_found_signs | 91.6 (88.2 to 94.0) | 47.0 (39.1 to 55.2) | 83.9 (76.2 to 89.5) | 0.0 (0.0 to 3.3) |
| cells_right | 90.5 (86.7 to 93.3) | 79.9 (74.8 to 84.2) | 87.4 (81.1 to 91.8) | - |
| cells_placed | 67.3 (58.0 to 75.4) | - | 62.7 (53.0 to 71.5) | - |
| grid_right | 67.9 (61.8 to 73.3) | 30.6 (24.2 to 37.8) | 73.2 (66.8 to 78.8) | 0.0 (0.0 to 3.3) |

Difference from MethodTrace on the same papers, in points:

| measure | GROBID | Docling | Plain text |
|---|---|---|---|
| text_found | -0.8 (-1.0 to -0.6) | +0.0 (-0.0 to +0.0) | +0.0 (-0.0 to +0.0) |
| text_in_xml | +3.2 (+2.9 to +3.5) | -0.5 (-0.9 to -0.2) | -2.2 (-2.6 to -1.8) |
| in_order | -0.8 (-1.3 to -0.4) | +0.1 (-0.1 to +0.3) | +0.0 (-0.0 to +0.1) |
| headings_found | -13.3 (-15.3 to -11.4) | -11.6 (-15.6 to -7.7) | -93.7 (-95.3 to -92.2) |
| headings_right | +10.9 (+7.7 to +14.1) | +6.9 (+3.6 to +10.1) | - |
| headings_right_all | +16.0 (+13.6 to +18.4) | +10.0 (+6.8 to +13.2) | - |
| tables_found | -28.8 (-37.4 to -20.3) | +2.3 (-1.4 to +6.1) | -95.4 (-98.7 to -92.2) |
| tables_right | +1.0 (-2.4 to +4.3) | -1.2 (-4.0 to +1.5) | - |
| cells_found | -44.8 (-54.0 to -35.7) | -7.4 (-14.6 to -0.3) | -92.1 (-95.0 to -89.2) |
| cells_found_signs | -44.6 (-53.7 to -35.4) | -7.6 (-14.8 to -0.5) | -91.6 (-94.5 to -88.7) |
| cells_right | -10.6 (-15.9 to -5.3) | -3.1 (-8.1 to +1.8) | - |
| cells_placed | - | -4.5 (-12.9 to +3.8) | - |
| grid_right | -37.3 (-45.3 to -29.3) | +5.4 (-1.8 to +12.5) | -67.9 (-73.6 to -62.1) |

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
  "Abstract". This helps MethodTrace most (9 points; Docling 6, GROBID 4),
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
is not measured. The exact definitions are in the docstring of
`evaluation/other_tools.py`. They differ from those of
[pdf_vs_xml.md](pdf_vs_xml.md) (tables are matched by their words, not by
their caption number, and a missed table counts in every table measure), so the
numbers for MethodTrace are not the same there.

**Tables printed sideways.** This was looked at after the results were
seen. 36 of the 447 tables, in 14
papers, are printed sideways. There Docling found 72% of the cells and
MethodTrace 93%. In the other 411 tables the grid was right in 77% of
the tables for Docling and in 69% for MethodTrace (difference 7.6 points, 0.3 to
15.0), and 88% and 92% of the cells were found (difference -4.2, -12.4
to 4.1). So for upright tables Docling is probably the better choice; this
needs a test on other papers.

## Time

Seconds per paper on the same computer (Intel Xeon 2.10 GHz, 4 cores, no
GPU), one paper after another with nothing else running, on 20 of the
papers (two per year, 13 pages on average):

| tool | cores | median | mean |
|---|---|---|---|
| MethodTrace (with its rules and checks) | 1 | 0.5 | 0.5 |
| GROBID (as a service) | up to 4 | 2.1 | 2.1 |
| Docling | 4 | 14.5 | 18.6 |

Starting the program is not counted. On one core Docling took 41 seconds per paper (mean of 6
papers; 18 seconds for the same papers on 4 cores). With a GPU Docling is
faster; that was not measured.

## Data and method

- Papers: 200 of the 2000 research articles of
  [pdf_vs_xml.md](pdf_vs_xml.md), 20 per year from 2016 to 2025, drawn at
  random before any other tool had read them
  ([papers.txt](pdf_tools/papers.txt)). No rule of MethodTrace was
  written on them.
- MethodTrace 0.3.0 (release 0.4.0, which changed the reading of headings
  and tables, has not been measured here; pypdfium2 5.16.0),
  GROBID 0.9.1 (official image with
  the CRF models, `processFulltextDocument`, no lookup of references
  online), Docling 2.159.2 (default layout and table models, OCR off, CPU),
  plain text with pypdfium2 5.16.0. All read all 200 papers without an
  error.
- `evaluation/other_tools.py` writes each output in one form and measures
  all with the same code. It was written and corrected on 60 other papers and
  not changed after any result of the 200 was seen, but for the four
  measures added later (above). The corrections took
  away disadvantages that came from the form alone. For the other tools:
  running text is compared by its letters alone, without spaces and
  digits; a table counts even if the
  tool missed its caption; a caption that Docling has as the first table
  row is taken out; and a row in which Docling marks one cell as a column
  heading is a heading row. For all, but it helped MethodTrace most:
  headings_right leaves out the headings of the title page and the end
  (headings_right_all does not).
- Weights and intervals as in [pdf_vs_xml.md](pdf_vs_xml.md) (journals as
  units; a star marks papers as units). All values are in
  [summary.csv](pdf_tools/summary.csv).

      python evaluation/other_tools.py convert docling JSON_FOLDER RUN_DOCLING
      python evaluation/other_tools.py compare SAMPLE.csv XML_RUN MethodTrace=RUN Docling=RUN_DOCLING --out REPORT
