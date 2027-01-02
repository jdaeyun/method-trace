# PDF reading against the XML of the same papers

MethodTrace reads PDFs and JATS XML. Papers in the PubMed Central open
access subset come in both formats, so the PDF reader's output can be
compared with the XML reader's output on the same papers: the XML is
tagged by the publisher, so it stands in for the answer. This page gives
the results on a random sample of 2600 papers that were not used to write
the rules, read with release 0.10.0. The same papers were read with
the releases before; what changed is [below](#compared-with-earlier-releases).
When these papers show that a new version reads something worse, the cause is
looked for, and corrected, on other papers.

In short, for research articles: the running text is almost all there
(99%), most headings are found (94.6%), and 96.3% of the words are in the
same part. Tables are the weak point: 97% of the cells have the same
text, but only 85.9% also have the same column heading and row label.

**What the numbers do not say.** They say how the two readers agree, not
how correct either is. The XML is not a perfect answer: some publishers
tag a part in an unusual way, and those disagreements count against the
PDF here. The papers are all open access, in English and in PubMed
Central; 100 papers from arXiv, set in LaTeX, are measured
[on another page](pdf_tools_arxiv.md). How well other PDFs are read has not been measured.

## Data and method

- Papers: for each year from 2016 to 2025, 200 research articles, 30
  reviews and 30 case reports (the `article-type` of the XML), 2600 in
  all. `corpus/draw_years.py` drew works with a PMC ID at random from
  OpenAlex and took, in random order, those of the open access subset
  that are in English and have a PDF in the PMC AWS bucket. Papers used
  while the tool was developed were left out beforehand. About half of
  the papers are from journals of which other papers had been used; they
  are shown apart below.
- The sample was drawn after 0.3.0 was released (seed 20261225, December
  2026). The new rules since then were written on other papers, but
  after the results of the release before on this sample were known: they
  showed that tables were the weak point, and most new rules are for tables.
- Tool: MethodTrace 0.10.0 (the package as built before the release),
  pypdfium2 5.16.1, pypdf 7.4.2,
  Python 3.13.18, default options. Both formats read with

      methodtrace batch transparency FILES --sentences --tables --out RUN

- Measures: `evaluation/pdf_xml_report.py`, which uses
  `structure_vs_xml.py` and `tables_vs_xml.py` (their docstrings define
  each measure). One PDF has no text; it counts as a
  paper of which nothing was found.
- The numbers are for research articles unless a table says otherwise.
  They are percentages, weighted so that each year and article type
  counts as much as it has papers in PubMed Central. Intervals are 95%, with journals
  as units, since papers of one journal look alike. A star marks
  intervals with papers as units, used where there are few journals or
  one journal has most of the papers; these may be too narrow. The rule
  for the second case was added after the results were seen, because
  intervals of publishers such as Nature Portfolio (about three
  quarters Scientific Reports) came out too narrow; it changes intervals only, not values.
- Files: [sample.csv](pdf_vs_xml/sample.csv) (PMC ID with version, year,
  article type, publisher, journal, weight and the sha256 of both files
  of each paper), [draw.json](pdf_vs_xml/draw.json) (seed, query and how
  many papers were passed over, and why) and
  [summary.csv](pdf_vs_xml/summary.csv) (every measure for every group,
  with both kinds of interval).

## Text and parts

Each paper counts the same whatever its length:

| measure | what it is | median | mean (95% interval) |
|---|---|---|---|
| body_recall | running text of the XML found in the PDF text | 99.7 | 99.1 (98.7 to 99.3) |
| body_precision | running text of the PDF found in the XML text | 99.0 | 97.8 (97.5 to 98.1) |
| sentence_f1 | sentence ends at the same place (running text) | 100.0 | 99.2 (99.0 to 99.4) |
| headings_found | XML section headings that are PDF headings too | 100.0 | 94.6 (93.6 to 95.5) |
| part_agreement | words found in both with the same part | 99.2 | 96.3 (95.8 to 96.8) |

Pooled over words:

| part (pooled over words) | recall | precision |
|---|---|---|
| methods | 97.8 (97.1 to 98.4) | 95.8 (94.8 to 96.6) |
| results | 98.7 (98.3 to 99.1) | 94.2 (93.0 to 95.1) |
| back matter | 81.5 (77.6 to 84.9) | 69.5 (65.0 to 73.7) |

Recall: XML words of the part that the PDF reader puts in the same
part; precision: PDF words of the part that the XML has in that part.
A phrase that stands in a text more than once is compared with all its
places.

In 12 of the 2000 papers less than 90% of the XML's running text was
found in the PDF text. In 150 papers less than 90% of the words are in
the same part. A Methods part was found in both texts for 1855 papers,
in the XML only for 11 and in the PDF only for 3.

Back matter (acknowledgements, funding, conflicts of interest, author
contributions) agrees least. Of the words the PDF reader puts there, 70%
are back matter in the XML too and 25% are not in the XML text at all
(such as page notes, licence and journal lines); 2% are table and figure text
and 1% the reference list. Of the words it puts in Results, 94%
are Results in the XML, 2% are table and figure text and 2% are not in
the XML; for Methods, 96% are Methods, 2% are not in the XML and
1% are in a part with another name.

## Tables

| measure | what it is | share (95% interval) |
|---|---|---|
| tables_found | XML tables found in the PDF (by caption number) | 98.9 (98.0 to 99.3) |
| cells_found | XML body cells with the same text in a PDF cell of that table | 96.9 (96.0 to 97.6) |
| cells_placed | ... with the same column heading and row label too | 85.9 (83.7 to 87.7) |
| grid_right | tables whose grid is right (below) | 86.8 (85.0 to 88.3) |

Pooled over cells, or over tables for the first and last line. In all,
4628 of 4688 tables were found (98.7%; the shares in the table weight the
papers, see above); 1% of the XML cells in them are inside a
larger PDF cell (cells or rows joined), and 4% of the PDF body cells are
no XML cell of that table.

Cell texts are mostly found, but for about one cell in eight the column
heading or row label is not the same: the PDF header may lack upper header rows (a
heading that spans several columns) or be empty, and row labels of
grouped rows differ. Some of it is the XML's doing: where a publisher
tagged the second row of a header ("n | %" under "Men | Women") as body,
the cells count as different although the PDF was read right. Values
that depend on the column heading (`values` in a profile) are therefore
less reliable from PDFs than from XML.

**Signs.** The comparison of texts leaves out signs, so lost signs are
counted on their own, in the cells found with the same text:

| sign | lost in the PDF | papers |
|---|---|---|
| minus before a number | 8 of 9033 cells (0.1%) | 5 |
| plus-minus | 0 of 17142 cells | 0 |
| less than, at most, at least | 5 of 6814 cells (0.1%) | 3 |

They are in few papers. Where a font does not say which sign a character
is, the reader looks at its shape; where that fails too, a whole table can
lose them ("-0.67" is read as "0.67").
`reading_lost_signs` in papers.csv (`qc_lost_signs` up to release 0.4.0)
counts characters without a Unicode value that stand where a sign may
be. It does not catch every case: it is 0
for 4 of these 5 papers with a lost minus and for 2 of the 3 with a lost
comparison sign. Check
values taken from PDF tables against the PDF.

**Grid.** Leaving headings aside: a table's grid was counted as wrong
when less than 60% of the XML's neighbouring cells (side by side, or one
above the other) are neighbours in the PDF, and as right when 90% or
more are (tables with four body cells or more). `table_check` in
tables.csv marks the tables that look wrong from the PDF alone:

| grid | tables | marked |
|---|---|---|
| wrong (< 60%) | 222 | 84 (38%) |
| between | 386 | 91 (24%) |
| right (>= 90%) | 4012 | 241 (6%) |

So about a fifth of the marked tables are wrong, and three fifths of the
wrong ones have no mark: a table without a mark is not sure to be right.

`table_level` sorts all tables, by their mark and by how plain their layout
is. The same tables by their level:

| table_level | tables | grid right | between | grid wrong | cells with the same column heading and row label |
|---|---|---|---|---|---|
| clear | 3111 | 91.8% | 5.2% | 3.0% | 91.4% |
| ordinary | 1093 | 83.7% | 12.2% | 4.1% | 79.1% |
| doubtful | 416 | 57.9% | 21.9% | 20.2% | 70.2% |

(Without weights; the last column pools the cells.) The levels say where to
look first, not which tables are right.

**Tagged PDFs.** A tagged PDF may say itself which text is a table cell,
and the reader uses that where it can:

| tagged | signs lost | papers with tables | tables_found | cells_found | cells_placed | grid_right | minus signs lost |
|---|---|---|---|---|---|---|---|
| yes | no | 231 | 98.6 (96.8 to 99.4) | 95.2 (90.4 to 97.7) | 87.8 (81.2 to 92.4) | 89.5 (86.2 to 92.0) | 1 of 1112 |
| yes | yes | 10 | 100.0 | 94.8 | 88.6 | 83.0 | 0 of 60 |
| no | no | 1077 | 99.0 (98.2 to 99.5) | 97.5 (97.0 to 97.9) | 85.5 (83.3 to 87.4) | 86.8 (84.8 to 88.6) | 4 of 6976 |
| no | yes | 115 | 97.7 (88.1 to 99.6) | 96.4 (93.8 to 98.0) | 83.8 (76.7 to 89.1) | 80.9 (74.8 to 85.9) | 3 of 885 |

"Signs lost" here is a paper with `reading_lost_signs` above 0. Only 10 tagged
PDFs with tables have lost signs, too few to say more.

## Transparency items

| item | rate from XML | rate from PDF | PDF minus XML (points) | found in the PDF, if in the XML | found in the XML, if in the PDF |
|---|---|---|---|---|---|
| coi | 94.7 | 94.8 | 0.1 (-0.9 to 1.2) | 99.5 (99.1 to 99.8) | 99.4 (97.3 to 99.9) |
| fund | 74.5 | 71.6 | -2.9 (-3.9 to -1.8) | 95.6 (94.1 to 96.8) | 99.5 (98.9 to 99.8) |
| reg | 6.4 | 6.3 | -0.1 (-0.2 to 0.1) | 98.9 (94.0 to 99.8) | 100.0 (95.8 to 100.0) |
| data | 30.3 | 31.1 | 0.8 (-0.1 to 1.7) | 99.5 (98.3 to 99.9) | 97.0 (92.8 to 98.8) |
| code | 4.4 | 4.4 | 0.1 (-0.1 to 0.2) | 100.0 (93.1 to 100.0) | 98.4 (91.1 to 99.7) |
| reporting | 6.8 | 7.1 | 0.4 (0.0 to 0.7) | 100.0 (95.6 to 100.0) | 95.1 (87.7 to 98.2) |

These say how often the PDF gives the same answer as the XML, not
whether either answer is right. Funding is the item PDFs miss most: from
PDFs alone its rate is 2.9 points lower. A correction from a judged
sample (`map --reference`, see [ppi_coverage.md](ppi_coverage.md))
removes such a bias only if the judged papers are read from the same
format as the rest.

## By year

200 research articles a year:

| year | body_recall | headings_found | part_agreement | cells_placed | tagged PDFs | with a note on the reading | PDFs with signs lost |
|---|---|---|---|---|---|---|---|
| 2016 | 99.2 (98.4 to 99.6) | 94.3 (92.3 to 95.9) | 96.7 (95.1 to 97.8) | 88.0 (82.7 to 91.8) | 17% | 0 | 8% |
| 2017 | 99.2 (98.7 to 99.5) | 93.2 (91.0 to 94.8) | 95.6 (93.6 to 97.0) | 86.5 (79.8 to 91.2) | 16% | 0 | 8% |
| 2018 | 99.1 (98.4 to 99.4) | 93.4 (90.9 to 95.3) | 97.0 (95.7 to 97.9) | 83.4 (74.0 to 89.9) | 14% | 1 | 12% |
| 2019 | 98.9 (97.3 to 99.6) | 93.6 (91.4 to 95.2) | 95.6 (94.1 to 96.7) | 84.7 (77.6 to 89.9) | 8% | 1 | 8% |
| 2020 | 99.2 (98.7 to 99.5) | 93.4 (91.1 to 95.2) | 95.9 (94.1 to 97.1) | 86.6 (82.0 to 90.1) | 12% | 0 | 10% |
| 2021 | 99.0 (97.4 to 99.6) | 95.3 (93.4 to 96.6) | 97.4 (96.3 to 98.2) | 86.5 (80.8 to 90.7) | 8% | 1 | 12% |
| 2022 | 99.5 (99.2 to 99.6) | 95.1 (93.1 to 96.6) | 95.6 (93.5 to 97.1) | 84.9 (80.7 to 88.4) | 14% | 0 | 8% |
| 2023 | 98.8 (97.3 to 99.5) | 94.0 (91.4 to 95.9) | 95.7 (93.6 to 97.1) | 85.6 (80.6 to 89.4) | 13% | 0 | 9% |
| 2024 | 98.9 (97.3 to 99.5) | 94.9 (93.3 to 96.2) | 96.6 (94.9 to 97.7) | 85.5 (79.0 to 90.3) | 26% | 0 | 7% |
| 2025 | 99.1 (98.7 to 99.4) | 96.2 (95.2 to 97.0) | 97.0 (96.1 to 97.7) | 86.7 (79.7 to 91.6) | 38% | 0 | 2% |

There is no clear trend in the agreement. PDFs of 2024 and 2025 are
tagged more often than those before. Which publishers the papers of a
year come from changes too, so a difference between years need not come
from the PDFs' age:

| publisher | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|
| Multidisciplinary Digital Publishing Institute | 4% | 6% | 6% | 14% | 20% | 23% | 20% | 24% | 12% | 16% |
| BioMed Central | 14% | 8% | 11% | 12% | 5% | 12% | 9% | 6% | 10% | 8% |
| Nature Portfolio | 12% | 10% | 10% | 10% | 6% | 7% | 6% | 8% | 5% | 10% |
| Frontiers Media | 5% | 8% | 6% | 8% | 7% | 8% | 13% | 8% | 8% | 10% |
| Public Library of Science | 14% | 10% | 8% | 7% | 5% | 4% | 3% | 4% | 4% | 4% |
| Elsevier BV | 4% | 3% | 4% | 5% | 9% | 7% | 8% | 8% | 8% | 5% |
| Springer Science+Business Media | 5% | 7% | 2% | 6% | 4% | 6% | 5% | 8% | 5% | 2% |
| Wiley | 6% | 4% | 6% | 3% | 2% | 4% | 5% | 2% | 6% | 10% |

## By publisher

Publishers with 30 research articles or more, as OpenAlex names them.
Many of these groups are small; the intervals say how much.

| publisher | papers | body_recall | headings_found | part_agreement | cells_found | cells_placed |
|---|---|---|---|---|---|---|
| Multidisciplinary Digital Publishing Institute | 291 | 99.6 (99.6 to 99.7) | 99.1 (98.7 to 99.3) | 98.8 (98.5 to 99.0) | 96.2 (95.3 to 97.0) | 77.2 (71.7 to 82.0) |
| BioMed Central | 193 | 99.8 (99.7 to 99.8) | 98.0 (97.0 to 98.6) | 97.7 (96.7 to 98.4) | 98.7 (97.8 to 99.2) | 93.7 (91.7 to 95.2) |
| Nature Portfolio | 164 | 97.5 (97.2 to 97.7)* | 89.2 (88.0 to 90.3)* | 95.4 (92.8 to 97.1)* | 98.7 (96.6 to 99.5)* | 93.4 (86.2 to 97.0)* |
| Frontiers Media | 160 | 99.8 (99.7 to 99.8) | 98.9 (98.0 to 99.4) | 97.7 (97.2 to 98.1) | 99.3 (98.9 to 99.5) | 90.8 (86.6 to 93.7) |
| Public Library of Science | 126 | 99.8 (99.7 to 99.9)* | 92.0 (90.9 to 92.9)* | 97.6 (96.0 to 98.6)* | 99.0 (98.2 to 99.5)* | 89.2 (83.2 to 93.2)* |
| Elsevier BV | 121 | 98.4 (95.4 to 99.5) | 96.2 (94.0 to 97.6) | 96.4 (93.9 to 98.0) | 95.8 (92.7 to 97.6) | 86.5 (81.2 to 90.4) |
| Springer Science+Business Media | 99 | 98.1 (92.6 to 99.5) | 97.1 (94.7 to 98.4) | 96.6 (94.3 to 98.0) | 93.5 (85.1 to 97.3) | 84.9 (75.2 to 91.2) |
| Wiley | 96 | 98.3 (96.8 to 99.1) | 95.9 (93.8 to 97.3) | 95.5 (93.2 to 97.1) | 95.2 (92.1 to 97.1) | 86.9 (81.2 to 91.1) |
| Oxford University Press | 51 | 99.6 (99.4 to 99.7) | 92.1 (88.4 to 94.7) | 96.4 (93.7 to 97.9) | 98.4 (97.0 to 99.1) | 82.5 (64.2 to 92.5) |
| Hindawi Publishing Corporation | 44 | 99.8 (99.7 to 99.8) | 97.6 (96.2 to 98.5) | 99.4 (99.1 to 99.6) | 97.7 (94.3 to 99.1)* | 89.7 (81.9 to 94.4)* |
| American Chemical Society | 41 | 99.3 (99.0 to 99.5)* | 82.9 (79.6 to 85.7)* | 97.1 (93.5 to 98.8)* | 99.5 (99.0 to 99.8)* | 79.8 (60.8 to 91.0)* |
| Springer Nature | 36 | 99.6 (99.3 to 99.8) | 91.5 (85.5 to 95.1) | 94.5 (88.0 to 97.6) | 97.6 | 78.2 |
| BMJ | 35 | 99.3 (99.1 to 99.4)* | 92.4 (89.9 to 94.4)* | 96.9 (95.6 to 97.8)* | 98.4 (96.4 to 99.3)* | 89.9 (82.4 to 94.5)* |
| SAGE Publishing | 32 | 99.1 (98.5 to 99.4) | 98.2 (95.7 to 99.3) | 95.0 (87.0 to 98.2) | 98.0 | 91.9 |

Part of the low headings_found comes from headings that only the XML has.
On development papers most Nature Portfolio PDFs print no "Introduction",
the PDFs of PLOS say "Data Availability Statement" where the XML says "Data
Availability", and "Supplementary Material" is a heading that the XML adds
for ACS and BMJ. In the papers of the table the PDF lacks these in 128 of 164
(Nature Portfolio), 125 of 126 (PLOS), 36 of 41 (ACS) and 21 of 35 (BMJ).
Without eight headings of this kind, and with all headings of a publisher
counted together, headings_found goes from 88.4 to 94.2 (Nature Portfolio),
92.3 to 97.7 (PLOS), 82.0 to 86.8 (ACS) and 93.1 to 96.8 (BMJ). What is left
are mostly real errors.

## Journals seen before and others

"yes": other papers of the journal had been used to develop
the rules.

| journal seen before | papers | body_recall | headings_found | part_agreement | cells_found | cells_placed |
|---|---|---|---|---|---|---|
| yes | 1054 | 99.1 (98.5 to 99.5) | 95.0 (93.0 to 96.4) | 97.3 (96.5 to 97.9) | 97.9 (97.1 to 98.4) | 86.9 (83.9 to 89.4) |
| no | 946 | 99.1 (98.6 to 99.4) | 94.2 (93.2 to 95.1) | 95.3 (94.3 to 96.1) | 95.7 (93.9 to 97.0) | 84.5 (81.6 to 87.1) |

Part agreement is 2 points lower for journals not seen before
(interval of the difference 0.9 to 3.2), and so is the share of cells
found (0.5 to 3.8). For the other measures the interval of the difference
includes 0. The two groups also differ in
their publishers.

## By article type

The parts are those of a research article. Reviews and case reports are
shown to say what happens to other papers:

| article type | papers | body_recall | headings_found | part_agreement | methods_recall | methods_precision |
|---|---|---|---|---|---|---|
| research-article | 2000 | 99.1 (98.7 to 99.3) | 94.6 (93.6 to 95.5) | 96.3 (95.8 to 96.8) | 97.8 (97.1 to 98.4) | 95.8 (94.8 to 96.6) |
| review-article | 300 | 99.6 (99.5 to 99.7) | 96.9 (95.6 to 97.8) | 94.7 (91.4 to 96.8) | 93.8 (86.0 to 97.4) | 90.4 (79.8 to 95.8) |
| case-report | 300 | 99.4 (99.2 to 99.6) | 95.9 (92.7 to 97.8) | 87.5 (82.5 to 91.2) | 20.0 (11.7 to 31.9)* | 97.8 |

The low Methods recall of case reports is mostly not text that the PDF
reader lost: the XML often tags the section "Case presentation" or "Case
report" as methods, and the PDF reader, which sees only the heading,
gives it the part "other". Only 78 of the 300 case reports have a
Methods part in the XML at all. So for a paper that is not a research
article, what counts as Methods depends on the format; do not compare
such papers across formats by part.

## Speed

300 papers of the sample, chosen at random (11.1 pages on average), read
one after another on one core with `evaluation/speed.py`: text, tables,
rules and checks.

| | |
|---|---|
| seconds per paper | median 0.41, mean 0.46; 1 in 10 takes longer than 0.79 |
| seconds per page | 0.041 |
| computer | Intel Xeon at 2.10 GHz (4 cores, one used), Linux, a cloud machine |

Cloud machines differ much from one another, also from day to day: 0.8.0 took
0.36 seconds (median) on the same papers the day before. So releases are compared side by
side: on 80 of the papers, three times each in turn, 0.10.0 took 0.42 seconds per
paper and 0.9.2 took 0.41 (mean, with the start of the program). 0.9.2 takes as long as 0.8.0. 0.8.0 is about 5% slower than 0.7.0.

## Compared with earlier releases

The same papers and files, research articles. The difference is between
0.10.0 and 0.9.2 on the same papers, in points:

| measure | 0.3.0 | 0.4.0 | 0.5.0 | 0.6.0 | 0.7.0 | 0.8.0 | 0.9.2 | 0.10.0 | 0.10.0 minus 0.9.2 (95% interval) |
|---|---|---|---|---|---|---|---|---|---|
| body_recall | 99.0 | 99.0 | 99.0 | 99.0 | 99.0 | 99.1 | 99.1 | 99.1 | 0.03 (-0.02 to 0.07) |
| body_precision | 97.0 | 97.0 | 97.4 | 97.6 | 97.6 | 97.8 | 97.8 | 97.8 | 0.05 (0.02 to 0.08) |
| headings_found | 93.2 | 93.1 | 94.5 | 94.6 | 94.6 | 94.6 | 94.6 | 94.6 | 0.00 (-0.02 to 0.01) |
| part_agreement | 95.5 | 95.5 | 95.7 | 96.3 | 96.3 | 96.3 | 96.3 | 96.3 | 0.04 (0.01 to 0.07) |
| results, precision | 92.1 | 92.3 | 92.5 | 94.2 | 94.2 | 94.2 | 94.2 | 94.2 | -0.05 (-0.11 to 0.01) |
| back matter, precision | 67.3 | 66.7 | 67.1 | 69.6 | 69.6 | 69.6 | 69.6 | 69.5 | -0.03 (-0.13 to 0.07) |
| tables_found | 99.0 | 98.8 | 98.8 | 98.8 | 98.8 | 98.8 | 98.8 | 98.9 | 0.02 (-0.06 to 0.09) |
| cells_found | 92.8 | 96.1 | 96.3 | 96.8 | 96.8 | 96.8 | 96.9 | 96.9 | 0.05 (0.00 to 0.09) |
| cells_placed | 69.0 | 81.3 | 83.5 | 85.1 | 85.2 | 85.5 | 85.6 | 85.9 | 0.25 (0.11 to 0.39) |
| grid_right | - | 84.4 | 84.9 | 86.4 | 86.5 | 86.6 | 86.7 | 86.8 | 0.09 (0.00 to 0.18) |

0.10.0 reads abstracts, running headers, headings and tables over several pages in more layouts. In 692 of the
2600 PDFs the text or its parts are not the same as with 0.9.2, in 232 the tables. In research articles more cells are placed right
in 39 papers and fewer in 2; the grid of more tables is right in 5 and of fewer in 1.
The items are the same in all papers but 1, whose Funding statement is found now. The XML is read the same but for the sentences of 3 papers.

Little was different with 0.9.2 on these papers: its changes to the reading are for papers set as on
arXiv ([pdf_tools_arxiv.md](pdf_tools_arxiv.md)) and for raised numbers in tables. In 48 of the 2600 PDFs
the text is not the same, in 62 the tables. In research articles more cells are placed right in
8 papers and fewer in 2. The items are the same in all papers, from PDF and from XML. 0.9.0 and 0.9.1 read
papers as 0.8.0 does.

0.8.0 writes powers of ten and some letters differently from 0.7.0 ("10^5" for "105", in
XML too), so many texts are not the same, but little of what is
measured here is different. In 205 papers the authors' addresses are no longer
part of the introduction, which is most of the gain in body_precision. In 31
research articles more cells are placed right and in 3 fewer; the grid of more
tables is right in 5 and of fewer in 1. The items are the same in all papers
but 2, whose Funding statement is found now.

A little worse than with 0.7.0: a few more of the headings of 0.8.0 are not headings in
the XML (0.3 points, 0.1 to 0.5, on the 200 papers of
[pdf_tools.md](pdf_tools.md)). Headings of the XML are found less often in 3
papers, one of them of ACS (83.0 before), and more often in 3 others.

grid_right is counted a little differently since 0.6.0: the parts of a table
that goes on on the same page are compared one by one. The values of 0.4.0
and 0.5.0 were counted again (0.5.0 had 84.5 before), that of 0.3.0 was not
(75.5 the old way).

0.10.0 loses a minus in 8 cells of tables, as the releases since 0.6.0 (0.5.0: 10; 0.4.0: 34),
plus-minus in none (0.4.0: 301) and a comparison sign in 5, also as since 0.6.0 (0.5.0: 28;
0.4.0: 102). Tables whose grid is wrong have a mark in `table_check` in 38% of the cases (0.8.0 and 0.9.2: 39%;
0.6.0 and 0.7.0: 33%; 0.5.0: 24%), and those whose grid is right in 6% (before 0.8.0: 4%).

The newer releases read some of the XML differently as well (CHANGELOG.md).
About 2 of the 12 points of cells_placed from 0.3.0 to 0.4.0 come from that,
and next to nothing since.

## Do the same with your own papers

    python corpus/draw_years.py SAMPLE --years 2016-2025 --seed 1 \
        --quota research-article=200 --quota review-article=30 --quota case-report=30 --n 3000
    methodtrace batch transparency SAMPLE/xml --sentences --tables --out XML_RUN
    methodtrace batch transparency SAMPLE/pdf --sentences --tables --out PDF_RUN
    python evaluation/pdf_xml_report.py SAMPLE/sample.csv XML_RUN PDF_RUN --out REPORT

OpenAlex changes, so the same seed gives another sample later; sample.csv
above names the papers and file versions used here.
