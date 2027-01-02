# MethodTrace and other PDF readers on arXiv papers

MethodTrace's rules were written on medical articles from PubMed Central. How well
does it read papers of other fields, set in LaTeX? Here it is measured against the same three
tools as in [Other PDF tools](pdf_tools.md), on 100 whole papers and on 236 single tables from arXiv.

**In short**, for the 100 papers:

- **Headings: Docling and PyMuPDF4LLM are better.** Of Docling's headings 97% are right, of PyMuPDF4LLM's 96%, of
  MethodTrace's 93% and of GROBID's 92%. Docling also finds the most of the true headings: 93%, the other three 89%. MethodTrace also shows the run-in heads of
  paragraphs ("Theorem 1.", "Proof.") as headings. If these count as wrong, 78% of its headings are right
  and 95% of Docling's.
- **Tables: each has its strength.** What MethodTrace gives as a cell is right most
  often (96%; Docling 91%, PyMuPDF4LLM 86%). PyMuPDF4LLM finds the most cells (93%; MethodTrace and Docling
  85%). The grid is right in about as many tables for MethodTrace (78%) as for Docling (76%), and in
  fewer for PyMuPDF4LLM (68%).
- **Running text**: all four have nearly all of it, GROBID a little less.
- **MethodTrace needs captions.** It looks for tables by "Table 1". Of tables without a caption on single
  pages it finds none, where Docling and PyMuPDF4LLM find about 95%.

**Which one for papers that are not in PubMed Central?** If you need the text and the structure of a paper as right as possible,
and can wait, take **Docling**. Its headings are right more often, it finds tables without
captions, and it does not depend on rules written for one kind of paper. There are two exceptions:

- The numbers in tables: a cell that MethodTrace gives is right more often than one of
  Docling, and the grids are about equally good. If no cell should be missed, PyMuPDF4LLM finds the most.
- Very many papers without a GPU: MethodTrace is the fastest of the four (measured on [medical papers](pdf_tools.md#time), not on these).

Papers of other fields that are not set in LaTeX, such as those of most journals in the social sciences, have not been measured with any of the four.

**What the numbers do not say.** The measures are MethodTrace's own, and so is the code
that compares. MethodTrace's rules were changed after reading other papers of the same two
collections ([below](#what-was-known-before)); the other tools were not. All tools ran with their default
models, without a GPU. Formulas are not compared: MethodTrace does not read them.

## Whole papers: GroundTeX

[GroundTeX](https://huggingface.co/datasets/piushorn/groundtex) (Horn and Keuper, 2026, [arXiv:2612.07483](https://arxiv.org/abs/2612.07483))
has papers from arXiv that were set again from their LaTeX source, so that the text, the
headings and the cells of the tables are known. 100 of them were
drawn at random: 20 each from computer science, mathematics, physics, statistics with electrical engineering, and economics with
quantitative biology and finance; 1,838 pages. 55 of the papers have tables, 187 in all,
with 9,192 cells to compare (without headings and cells of a single character).

Percentages with 95% intervals:

| measure | MethodTrace | GROBID | Docling | PyMuPDF4LLM | Plain text |
|---|---|---|---|---|---|
| text_found | 99.6 (99.4 to 99.7) | 97.6 (97.1 to 98.1) | 99.8 (99.7 to 99.9) | 99.4 (99.2 to 99.6) | 99.7 (99.5 to 99.8) |
| in_order | 99.0 (98.3 to 99.5) | 96.1 (95.0 to 97.1) | 99.4 (98.9 to 99.7) | 99.6 (99.2 to 99.8) | 100.0 (100.0 to 100.0) |
| headings_found | 88.6 (84.6 to 92.1) | 88.8 (85.9 to 91.3) | 92.6 (89.0 to 95.5) | 88.8 (84.3 to 92.9) | 0.0 (0.0 to 0.0) |
| headings_right | 92.5 (90.2 to 94.7) | 92.0 (89.6 to 94.2) | 97.4 (96.2 to 98.5) | 95.6 (93.9 to 97.2) | - |
| headings_right_all | 88.2 (84.6 to 91.5) | 90.5 (87.9 to 92.9) | 96.9 (95.6 to 98.0) | 93.0 (90.3 to 95.4) | - |
| headings_right_with_run_in | 78.4 (72.9 to 83.3) | 87.7 (84.5 to 90.6) | 95.2 (93.3 to 96.8) | 94.0 (92.0 to 95.9) | - |
| tables_found | 92.5 (88.0 to 97.1) | 56.7 (46.9 to 66.5) | 97.3 (93.2 to 100.0) | 94.7 (90.0 to 98.5) | 0.0 (0.0 to 0.0) |
| tables_right | 93.8 (88.7 to 98.0) | 89.9 (84.2 to 95.4) | 91.2 (86.2 to 95.3) | 90.1 (83.9 to 95.3) | - |
| cells_found | 85.2 (77.1 to 92.5) | 35.1 (26.5 to 46.3) | 85.2 (78.5 to 91.0) | 93.0 (90.7 to 95.2) | 0.0 (0.0 to 0.0) |
| cells_found_signs | 85.2 (77.1 to 92.4) | 35.1 (26.5 to 46.1) | 84.9 (78.3 to 90.7) | 92.8 (90.4 to 94.9) | 0.0 (0.0 to 0.0) |
| cells_right | 95.8 (93.0 to 98.2) | 74.9 (66.1 to 82.2) | 90.6 (86.2 to 94.2) | 86.1 (81.7 to 89.9) | - |
| grid_right | 78.4 (69.8 to 86.6) | 7.0 (3.6 to 11.3) | 76.2 (66.5 to 85.2) | 68.1 (60.8 to 75.6) | 0.0 (0.0 to 0.0) |

Difference from MethodTrace on the same papers, in points:

| measure | GROBID | Docling | PyMuPDF4LLM |
|---|---|---|---|
| text_found | -2.0 (-2.5 to -1.5) | +0.2 (+0.1 to +0.4) | -0.2 (-0.3 to -0.1) |
| in_order | -2.9 (-4.1 to -1.7) | +0.4 (-0.1 to +1.0) | +0.6 (+0.1 to +1.2) |
| headings_found | +0.2 (-3.5 to +4.1) | +4.0 (+0.1 to +8.0) | +0.2 (-4.6 to +4.7) |
| headings_right | -0.5 (-3.4 to +2.5) | +4.9 (+2.5 to +7.5) | +3.1 (+0.3 to +6.1) |
| headings_right_all | +2.3 (-1.5 to +6.5) | +8.7 (+5.3 to +12.5) | +4.8 (+1.0 to +8.9) |
| headings_right_with_run_in | +9.3 (+5.0 to +13.8) | +16.9 (+11.8 to +22.3) | +15.6 (+10.5 to +21.2) |
| tables_found | -35.8 (-44.3 to -27.2) | +4.8 (-1.5 to +10.6) | +2.1 (-4.7 to +8.4) |
| tables_right | -3.9 (-11.4 to +3.6) | -2.6 (-8.8 to +3.5) | -3.7 (-9.9 to +1.9) |
| cells_found | -50.1 (-60.5 to -39.6) | 0.0 (-11.5 to +11.4) | +7.8 (+0.4 to +15.8) |
| cells_found_signs | -50.1 (-60.4 to -39.6) | -0.3 (-11.7 to +11.3) | +7.6 (+0.3 to +15.7) |
| cells_right | -20.9 (-30.5 to -13.0) | -5.2 (-10.3 to -0.8) | -9.7 (-13.7 to -6.4) |
| grid_right | -71.4 (-79.7 to -62.6) | -2.2 (-15.8 to +11.4) | -10.3 (-20.0 to -0.5) |

The measures are those of [Other PDF tools](pdf_tools.md#results), and "Plain text" is the same as there. The text and heading measures are means over papers. The table
measures are over all cells or tables. Different here:

- headings_right, headings_right_all: run-in heads of paragraphs are not counted, neither as right nor as
  wrong, nor is "Abstract", which the truth often lacks.
  headings_right_with_run_in: these run-in heads count as
  wrong, also those that the source makes with `\paragraph`. This one was added after the results were seen, to show how much the
  choice matters.
- A table of a tool can only belong to a table on the same page.
- text_in_xml and cells_placed are left out: the truth has no printed text for formulas, and marks only the
  first row of a table as headings.

**Tables without a caption.** 17 tabulars in the papers have no caption "Table N". They are left out above for all tools, as in
[Other PDF tools](pdf_tools.md), since the measures ask for numbered tables. But this helps MethodTrace, which looks for tables by their caption. These tabulars are
not mere layout: the 15 that have text (in 5 papers) have 8 to 120 cells, by a count alone; they have not been read.
If they are asked for too, the values are:

| measure | MethodTrace | GROBID | Docling | PyMuPDF4LLM |
|---|---|---|---|---|
| tables_found_with_uncaptioned | 90.6 (85.9 to 95.5) | 55.0 (45.2 to 65.2) | 97.0 (93.3 to 99.6) | 93.6 (89.1 to 97.6) |
| cells_found_with_uncaptioned | 85.1 (77.4 to 91.8) | 35.7 (27.2 to 46.1) | 85.1 (78.8 to 90.6) | 92.3 (89.8 to 94.6) |
| grid_right_with_uncaptioned | 76.0 (67.5 to 84.1) | 6.5 (3.3 to 10.5) | 76.5 (67.2 to 84.8) | 66.5 (59.3 to 73.7) |

MethodTrace's small lead over Docling in the grid is then gone, and Docling finds more of the tables (by 0.5 to 11.8 points). This count, too, was added after the
results were seen.

Papers with many cells weigh more in the table measures. As a mean over the 55 papers, cells_right is
92 (MethodTrace), 72 (GROBID), 77 (Docling) and 80 (PyMuPDF4LLM), and cells_found 87, 38, 85 and 94.

**By field.** No tool is the best in all fields. In economics, biology and finance MethodTrace finds 73% of the
cells, and Docling 91%:

| field | measure | MethodTrace | GROBID | Docling | PyMuPDF4LLM |
|---|---|---|---|---|---|
| computer science | cells_found | 93.0 (90.6 to 95.3) | 38.4 (22.8 to 60.9) | 75.2 (62.8 to 86.1) | 90.8 (85.0 to 94.7) |
| computer science | cells_right | 98.1 (95.7 to 99.6) | 77.8 (63.7 to 87.3) | 86.7 (76.8 to 93.8) | 85.6 (77.8 to 91.3) |
| computer science | grid_right | 88.5 (79.6 to 96.5) | 8.2 (2.2 to 15.6) | 60.7 (42.1 to 80.3) | 62.3 (47.3 to 77.2) |
| statistics, electrical engineering | cells_found | 87.9 (74.7 to 95.8) | 41.4 (25.1 to 58.3) | 90.8 (85.7 to 96.0) | 95.1 (92.1 to 97.7) |
| statistics, electrical engineering | cells_right | 99.3 (98.8 to 99.8) | 69.3 (51.7 to 82.8) | 94.0 (86.8 to 98.0) | 87.1 (76.7 to 92.8) |
| statistics, electrical engineering | grid_right | 81.5 (66.1 to 92.1) | 5.6 (0.0 to 12.5) | 79.6 (67.5 to 88.9) | 68.5 (54.8 to 82.1) |
| economics, biology, finance | cells_found | 73.4 (61.5 to 93.2) | 23.0 (12.2 to 39.6) | 91.4 (83.7 to 96.7) | 93.3 (90.0 to 97.4) |
| economics, biology, finance | cells_right | 92.0 (86.8 to 98.4) | 73.3 (57.6 to 87.3) | 95.2 (90.8 to 98.0) | 88.9 (83.6 to 95.8) |
| economics, biology, finance | grid_right | 64.5 (51.2 to 82.7) | 6.5 (0.0 to 16.7) | 87.1 (73.8 to 95.7) | 71.0 (62.9 to 82.2) |

With 15 to 18 papers a field the intervals are wide. Only 1 paper from mathematics and 5 from physics have tables, too few to say
anything. In mathematics all tools miss many headings (found: MethodTrace 82%, GROBID 85%, Docling 81%, PyMuPDF4LLM 67%), and MethodTrace's are right least
often (86%; Docling 98%).

## Single tables: pdf-parse-bench

[pdf-parse-bench](https://huggingface.co/datasets/piushorn/pdf-parse-bench) (Horn and Keuper, 2026, [arXiv:2603.18652](https://arxiv.org/abs/2603.18652))
has tables from arXiv papers on made-up single pages with text around them, in layouts drawn at random. The
tables have no captions. That is unlike a paper, and it is hard on MethodTrace and GROBID, which were made for whole papers. So
the same 236 tables of 50 PDFs were read in three forms:

1. the PDFs as they are;
2. each table on a page of its own, with a caption above it and some text below;
3. the same without the caption.

| PDFs | measure | MethodTrace | GROBID | Docling | PyMuPDF4LLM |
|---|---|---|---|---|---|
| as they are | tables_found | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 94.5 (91.2 to 97.0) | 94.9 (91.8 to 97.4) |
| as they are | cells_found | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 89.8 (84.0 to 94.3) | 91.8 (89.8 to 93.6) |
| as they are | cells_right | - | - | 95.4 (92.8 to 97.3) | 90.7 (88.6 to 92.6) |
| as they are | grid_right | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 77.1 (71.4 to 82.4) | 66.7 (61.0 to 72.5) |
| a page each, with a caption | tables_found | 99.6 (98.5 to 100.0) | 86.0 (82.3 to 89.7) | 90.7 (87.1 to 94.3) | 96.2 (93.3 to 98.4) |
| a page each, with a caption | cells_found | 96.5 (94.5 to 98.2) | 52.2 (46.6 to 58.0) | 88.4 (84.1 to 92.3) | 92.5 (90.9 to 94.0) |
| a page each, with a caption | cells_right | 97.1 (95.6 to 98.4) | 85.0 (82.2 to 87.7) | 95.9 (94.1 to 97.5) | 91.3 (89.4 to 93.0) |
| a page each, with a caption | grid_right | 87.0 (81.9 to 91.9) | 11.3 (7.7 to 15.5) | 72.7 (67.1 to 78.5) | 66.7 (61.0 to 72.1) |
| a page each, without a caption | tables_found | 82.2 (76.0 to 88.2) | 0.0 (0.0 to 0.0) | 91.5 (87.6 to 95.0) | 94.5 (91.0 to 97.4) |
| a page each, without a caption | cells_found | 85.1 (79.3 to 90.3) | 0.0 (0.0 to 0.0) | 88.0 (82.3 to 92.7) | 91.9 (90.1 to 93.4) |
| a page each, without a caption | cells_right | 97.3 (95.8 to 98.6) | - | 95.6 (93.2 to 97.4) | 91.3 (89.4 to 93.0) |
| a page each, without a caption | grid_right | 64.9 (56.5 to 73.5) | 0.0 (0.0 to 0.0) | 74.5 (69.0 to 79.8) | 64.9 (59.4 to 70.6) |

- The first form shows a real limit: on a single page, without captions, MethodTrace finds no table.
- The second is the easiest for a tool that looks for captions. There MethodTrace's grid is right more often than that of the
  others, by 8 to 20 points for Docling and 15 to 26 for PyMuPDF4LLM (95% intervals).
- In the third Docling's grid is right more often than MethodTrace's, by 1 to 18 points. It is not the same as the
  first because there is a page of text before the tables, and MethodTrace looks for tables without a caption from the second page on.
- On the 188 tables of the third form that MethodTrace, Docling and PyMuPDF4LLM all found, the grid is
  right in 78%, 81% and 68%. So what MethodTrace lacks there is mostly finding the table.

All cells count here, also headings. The pages of the second and third form were made with the table's own drawing
commands, so a table looks as it did. But a page with one table and a few lines is not a usual page, and Docling finds fewer
tables on such pages (91%) than in the PDFs as they are (94%); perhaps its layout model, which looks at the whole page, expects a
fuller one. The reason has not been looked into. So the second form is a little against Docling.

## What was known before

- **Papers used for the rules.** Both samples were drawn in two parts before anything was read. The first parts, 30 papers of GroundTeX and 50 PDFs of
  pdf-parse-bench, were read to find errors and to correct MethodTrace: among others
  tables with the caption below them, appendices, headings with a letter for a number, and footnote numbers in cells.
  The other tools were not changed, so this favours MethodTrace.
- **Papers used for the numbers.** The other parts, the 100 papers and 50 PDFs above, were measured
  once. Nobody had looked at them, and their errors have not been read, so that no rule can come from them.
- **One change before the numbers were known.** The version for the 100 papers was fixed, and the PDFs were then read by the tools. Before any result of
  MethodTrace was looked at, a review of the code found an error in reading tables
  beside a second column of text. It was corrected, and the version fixed again. The error was found in the code, not in
  the 100 papers.
- **The comparison itself** (which tables and headings count) was settled on the first parts. Corrections to it, such as "1Introduction" being the same heading as
  "1 Introduction", apply to all tools.

## Data and method

- GroundTeX: revision 307bd260, papers under CC BY submitted since 2021. Only papers whose source could be set again with tags are in the collection, so
  not every kind of layout is. The PDFs carry tags that arXiv's own PDFs do not have and that would
  tell a tool what is a heading or a cell. The link to them was taken out of the files; the pages are as they were, and all tools read the same files. Several tabulars under one
  caption are one table in parts. The 17 tabulars without a caption "Table N" are neither asked for nor counted against a tool, but
  in the measures with_uncaptioned.
- pdf-parse-bench: revision d63f48a6. One of 237 tables is left out, because no page could be made of it.
- MethodTrace: development versions of 0.9.2 (commit d524b89 for the 100 papers, 2902ec1 for the single tables);
  release 0.9.2 reads papers with the code of d524b89. 0.10.0 reads some papers differently and was not run on these. GROBID 0.9.1,
  Docling 2.159.2 and PyMuPDF4LLM 2.3, with the same settings as in [Other PDF tools](pdf_tools.md#data-and-method): no OCR, no GPU. All tools read all
  files without an error.
- 95% intervals: the papers (or PDFs) drawn again, 2,000 times for GroundTeX and 1,000 times for pdf-parse-bench, the same ones for all tools.
- The papers of both parts are in [papers.csv](pdf_tools_arxiv/papers.csv), all values in [summary.csv](pdf_tools_arxiv/summary.csv).
- The scripts are in [evaluation/arxiv/](https://github.com/jdaeyun/method-trace/tree/main/evaluation/arxiv), with the steps to
  repeat the comparison. They were put in order after the measurement; run on the same
  outputs, they give the same values.
