# MethodTrace and other PDF readers

How well MethodTrace, [GROBID](https://github.com/grobidOrg/grobid) and
[Docling](https://github.com/docling-project/docling) read the PDFs of 200
research articles, measured against the XML of the same papers. The tools
are made for different work, and only what they share is compared here:
running text, headings and tables.

**Which one for what**, from the results below:

- **MethodTrace**: many papers on an ordinary computer without a GPU, when
  the text, the headings, the tables and the parts of the paper (Methods,
  Results, ...) matter. It is the fastest of the three and finds the most headings, but
  it also shows the most that are none: 78% of its headings are headings in
  the XML too, against 82% of Docling's and 88% of GROBID's. Of the three it found the most table cells, and more often
  gave them the right column heading and row label than Docling. It is
  written for research articles and has not been measured on other
  documents.
- **Docling**: scanned PDFs (it has OCR), other file formats such as Word
  and slides, and documents that are not research articles. **That is
  what it is made for and is not compared here.** On these papers its
  headings were more often right than MethodTrace's, and it kept the grid
  of about as many tables (the difference is within the uncertainty of 200
  papers).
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
| text_found | 99.6 (99.6 to 99.7) | 98.9 (98.6 to 99.1) | 99.6 (99.5 to 99.7) | 99.6 (99.5 to 99.7) |
| text_in_xml | 95.4 (94.9 to 95.8) | 98.7 (98.4 to 99.0) | 95.0 (94.5 to 95.4) | 93.3 (92.8 to 93.8) |
| in_order | 98.7 (98.4 to 98.9) | 97.8 (97.3 to 98.2) | 98.8 (98.5 to 99.0) | 98.7 (98.4 to 98.9) |
| headings_found | 94.7 (93.1 to 96.0) | 80.4 (78.0 to 82.6) | 82.1 (77.1 to 86.2) | 0.0 (0.0 to 2.4) |
| headings_right | 84.3 (80.2 to 87.7) | 92.1 (89.9 to 93.8) | 88.0 (85.9 to 89.9) | - |
| headings_right_all | 78.5 (74.8 to 81.7) | 88.2 (85.4 to 90.4) | 82.1 (80.2 to 83.9) | - |
| tables_found | 95.8 (91.2 to 98.1) | 66.6 (58.4 to 73.8) | 97.8 (95.6 to 98.9) | 0.0 (0.0 to 3.3) |
| tables_right | 94.3 (90.9 to 96.5) | 95.0 (90.7 to 97.3) | 92.8 (88.7 to 95.5) | - |
| cells_found | 95.4 (92.9 to 97.1) | 47.3 (39.3 to 55.4) | 84.8 (77.1 to 90.2) | 0.0 (0.0 to 3.3) |
| cells_found_signs | 95.2 (92.6 to 96.8) | 47.1 (39.1 to 55.2) | 84.1 (76.3 to 89.7) | 0.0 (0.0 to 3.3) |
| cells_right | 92.7 (88.9 to 95.2) | 79.9 (74.8 to 84.2) | 87.4 (81.1 to 91.8) | - |
| cells_placed | 80.8 (73.5 to 86.4) | - | 65.3 (55.6 to 73.9) | - |
| grid_right | 78.5 (71.9 to 83.9) | 30.9 (24.4 to 38.3) | 73.2 (66.8 to 78.8) | 0.0 (0.0 to 3.3) |

Difference from MethodTrace on the same papers, in points:

| measure | GROBID | Docling | Plain text |
|---|---|---|---|
| text_found | -0.8 (-1.0 to -0.6) | +0.0 (-0.0 to +0.0) | +0.0 (-0.0 to +0.0) |
| text_in_xml | +3.3 (+3.0 to +3.7) | -0.4 (-0.7 to -0.1) | -2.1 (-2.4 to -1.7) |
| in_order | -0.8 (-1.3 to -0.4) | +0.1 (-0.1 to +0.3) | +0.0 (-0.0 to +0.1) |
| headings_found | -14.4 (-16.4 to -12.4) | -12.7 (-16.6 to -8.7) | -94.7 (-96.2 to -93.3) |
| headings_right | +7.8 (+4.6 to +11.0) | +3.7 (+0.5 to +7.0) | - |
| headings_right_all | +9.7 (+7.6 to +11.8) | +3.7 (+0.6 to +6.8) | - |
| tables_found | -29.3 (-37.6 to -20.9) | +1.9 (-1.8 to +5.7) | -95.8 (-99.1 to -92.6) |
| tables_right | +0.6 (-2.7 to +3.9) | -1.6 (-4.4 to +1.3) | - |
| cells_found | -48.1 (-56.7 to -39.5) | -10.6 (-17.3 to -3.9) | -95.4 (-97.5 to -93.4) |
| cells_found_signs | -48.1 (-56.7 to -39.5) | -11.1 (-17.8 to -4.3) | -95.2 (-97.2 to -93.1) |
| cells_right | -12.7 (-17.7 to -7.8) | -5.3 (-9.9 to -0.7) | - |
| cells_placed | - | -15.5 (-23.7 to -7.3) | - |
| grid_right | -47.7 (-55.3 to -40.0) | -5.3 (-12.1 to +1.4) | -78.5 (-84.5 to -72.5) |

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
  "Abstract". This helps MethodTrace and Docling most (6 points each;
  GROBID 4),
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
MethodTrace 94%. In the other 411 tables the grid was right in 77% of
the tables for Docling and in 79% for MethodTrace (difference -2.4 points,
-9.3 to 4.6), and 88% and 96% of the cells were found (difference -7.8,
-15.5 to 0.0). So for upright tables the grids are about equally good.

## Time

Seconds per paper on the same computer (Intel Xeon 2.10 GHz, 4 cores, no
GPU), one paper after another with nothing else running, on 20 of the
papers (two per year, 13 pages on average). MethodTrace was timed with
release 0.3.0; 0.5.0 takes about as long
([pdf_vs_xml.md](pdf_vs_xml.md#speed)):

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
  written on them, but the new rules of 0.4.0 and 0.5.0 came after the
  results of the release before on them were known: 0.3.0 had found fewer
  cells (92%), and the grid of fewer tables was right (68%, Docling 73%).
- MethodTrace 0.5.0 (pypdfium2 5.16.1),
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
  heading is a heading row. For all: headings_right leaves out the headings of the title page and the end
  (headings_right_all does not).
- Weights and intervals as in [pdf_vs_xml.md](pdf_vs_xml.md) (journals as
  units; a star marks papers as units). All values are in
  [summary.csv](pdf_tools/summary.csv).

      python evaluation/other_tools.py convert docling JSON_FOLDER RUN_DOCLING
      python evaluation/other_tools.py compare SAMPLE.csv XML_RUN MethodTrace=RUN Docling=RUN_DOCLING --out REPORT
