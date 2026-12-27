# PDF reading against the XML of the same papers

MethodTrace reads PDFs and JATS XML. Papers in the PubMed Central open
access subset come in both formats, so the PDF reader's output can be
compared with the XML reader's output on the same papers: the XML is
tagged by the publisher, so it stands in for the answer. This page gives
the results on a random sample of 2600 papers that were not used to write
the rules, read with release 0.4.0. The same papers were read with 0.3.0
before; what changed is [below](#compared-with-release-030).

In short, for research articles: the running text is almost all there
(99%), most headings are found (93%), and 95.5% of the words are in the
same part. Tables are the weak point: 96% of the cells have the same
text, but only 81% also have the same column heading and row label.

**What the numbers do not say.** They say how the two readers agree, not
how correct either is. The XML is not a perfect answer: some publishers
tag a part in an unusual way, and those disagreements count against the
PDF here. The papers are all open access, in English and in PubMed
Central; how well PDFs from elsewhere are read has not been measured.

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
  2026). The rules of 0.4.0 were written on other papers, but after the
  results of 0.3.0 on this sample were known: they showed that tables were
  the weak point, and most new rules are for tables.
- Tool: MethodTrace 0.4.0 from PyPI, pypdfium2 5.16.1, pypdf 7.4.2,
  Python 3.13.18, default options. Both formats read with

      methodtrace batch transparency FILES --sentences --tables --out RUN

- Measures: `evaluation/pdf_xml_report.py`, which uses
  `structure_vs_xml.py` and `tables_vs_xml.py` (their docstrings define
  each measure). Two PDFs count as papers of which nothing
  was found: one has no text, and one was not read because of a fault in
  0.4.0 ("min() iterable argument is empty"; CHANGELOG.md).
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
| body_recall | running text of the XML found in the PDF text | 99.7 | 99.0 (98.6 to 99.2) |
| body_precision | running text of the PDF found in the XML text | 98.0 | 97.0 (96.7 to 97.3) |
| sentence_f1 | sentence ends at the same place (running text) | 100.0 | 99.2 (99.0 to 99.4) |
| headings_found | XML section headings that are PDF headings too | 96.6 | 93.1 (92.0 to 94.0) |
| part_agreement | words found in both with the same part | 98.9 | 95.5 (94.8 to 96.1) |

Pooled over words:

| part (pooled over words) | recall | precision |
|---|---|---|
| methods | 97.2 (96.3 to 97.9) | 94.5 (93.2 to 95.6) |
| results | 98.6 (98.1 to 98.9) | 92.3 (91.2 to 93.3) |
| back matter | 80.7 (76.7 to 84.1) | 66.7 (60.4 to 72.5) |

Recall: XML words of the part that the PDF reader puts in the same
part; precision: PDF words of the part that the XML has in that part.
A phrase that stands in a text more than once is compared with all its
places.

In 15 of the 2000 papers less than 90% of the XML's running text was
found in the PDF text. In 198 papers less than 90% of the words are in
the same part. A Methods part was found in both texts for 1852 papers,
in the XML only for 14 and in the PDF only for 3.

Back matter (acknowledgements, funding, conflicts of interest, author
contributions) agrees least. Of the words the PDF reader puts there, 67%
are back matter in the XML too and 24% are not in the XML text at all
(such as page notes, licence and journal lines); 3% are the reference
list and 2% table and figure text. Of the words it puts in Results, 92%
are Results in the XML, 3% are table and figure text and 2% are not in
the XML; for Methods, 95% are Methods, 2% are in a part with another
name and 2% are not in the XML.

## Tables

| measure | what it is | share (95% interval) |
|---|---|---|
| tables_found | XML tables found in the PDF (by caption number) | 98.8 (98.0 to 99.3) |
| cells_found | XML body cells with the same text in a PDF cell of that table | 96.1 (95.1 to 96.9) |
| cells_placed | ... with the same column heading and row label too | 81.3 (79.2 to 83.3) |
| grid_right | tables whose grid is right (below) | 84.0 (82.1 to 85.8) |

Pooled over cells, or over tables for the first and last line. In all,
4625 of 4663 tables were found; 2% of the XML cells in them are inside a
larger PDF cell (cells or rows joined), and 4% of the PDF body cells are
no XML cell of that table.

Cell texts are mostly found, but for about one cell in seven the column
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
| minus before a number | 34 of 8991 cells (0.4%) | 10 |
| plus-minus | 301 of 17092 cells (1.8%) | 8 |
| less than, at most, at least | 102 of 6747 cells (1.5%) | 19 |

They are in few papers, but where a font does not say which sign a
character is, a whole table can lose them ("-0.67" is read as "0.67").
`reading_lost_signs` in papers.csv (`qc_lost_signs` up to release 0.4.0)
counts characters without a Unicode value that stand where a sign may
be. It does not catch every case: it is 0 for 5 of these 10 papers with a lost
minus, for 6 of the 8 with a lost plus-minus and for 5 of the 19 with a lost comparison sign. Check
values taken from PDF tables against the PDF.

**Grid.** Leaving headings aside: a table's grid was counted as wrong
when less than 60% of the XML's neighbouring cells (side by side, or one
above the other) are neighbours in the PDF, and as right when 90% or
more are (tables with four body cells or more). `table_check` in
tables.csv marks the tables that look wrong from the PDF alone:

| grid | tables | marked |
|---|---|---|
| wrong (< 60%) | 297 | 77 (26%) |
| between | 438 | 73 (17%) |
| right (>= 90%) | 3882 | 134 (3%) |

So about a quarter of the marked tables are wrong, and three quarters of the
wrong ones have no mark: a table without a mark is not sure to be right.

**Tagged PDFs.** A tagged PDF may say itself which text is a table cell,
and the reader uses that where it can:

| tagged | signs lost | papers with tables | tables_found | cells_found | cells_placed | grid_right | minus signs lost |
|---|---|---|---|---|---|---|---|
| yes | no | 230 | 98.6 (96.7 to 99.4) | 94.1 (89.3 to 96.8) | 82.4 (76.1 to 87.2) | 88.0 (84.4 to 90.8) | 1 of 1111 |
| yes | yes | 11 | 100.0 | 84.7 | 78.1 | 79.0 | 0 of 60 |
| no | no | 1046 | 99.0 (98.1 to 99.5) | 96.8 (96.2 to 97.3) | 81.0 (78.8 to 83.1) | 83.5 (81.3 to 85.5) | 6 of 6784 |
| no | yes | 145 | 98.0 (89.8 to 99.7) | 96.4 (93.9 to 97.9) | 81.9 (74.8 to 87.3) | 80.7 (74.4 to 85.8) | 27 of 1036 |

"Signs lost" here is a paper with `reading_lost_signs` above 0. Only 11 tagged
PDFs with tables have lost signs, too few to say more.

## Transparency items

| item | rate from XML | rate from PDF | PDF minus XML (points) | found in the PDF, if in the XML | found in the XML, if in the PDF |
|---|---|---|---|---|---|
| coi | 94.7 | 94.7 | 0.0 (-1.1 to 1.1) | 99.4 (98.9 to 99.7) | 99.4 (97.3 to 99.9) |
| fund | 74.5 | 71.7 | -2.8 (-3.9 to -1.6) | 95.5 (94.0 to 96.6) | 99.2 (98.4 to 99.5) |
| reg | 6.4 | 6.3 | -0.1 (-0.2 to 0.1) | 98.9 (94.0 to 99.8) | 100.0 (95.8 to 100.0) |
| data | 30.3 | 31.2 | 0.9 (0.0 to 1.8) | 99.3 (98.0 to 99.8) | 96.5 (92.4 to 98.4) |
| code | 4.4 | 4.4 | 0.1 (-0.1 to 0.2) | 100.0 (93.1 to 100.0) | 98.4 (91.1 to 99.7) |
| reporting | 6.8 | 7.0 | 0.3 (-0.1 to 0.7) | 99.0 (94.2 to 99.8) | 95.1 (87.5 to 98.2) |

These say how often the PDF gives the same answer as the XML, not
whether either answer is right. Funding is the item PDFs miss most: from
PDFs alone its rate is 2.8 points lower. A correction from a judged
sample (`map --reference`, see [ppi_coverage.md](ppi_coverage.md))
removes such a bias only if the judged papers are read from the same
format as the rest.

## By year

200 research articles a year:

| year | body_recall | headings_found | part_agreement | cells_placed | tagged PDFs | with a note on the reading | PDFs with signs lost |
|---|---|---|---|---|---|---|---|
| 2016 | 99.2 (98.4 to 99.6) | 92.8 (90.5 to 94.6) | 95.6 (93.7 to 97.0) | 84.0 (77.5 to 88.8) | 17% | 0 | 9% |
| 2017 | 99.2 (98.6 to 99.5) | 91.1 (89.0 to 92.8) | 94.9 (92.6 to 96.6) | 84.1 (78.8 to 88.2) | 16% | 0 | 12% |
| 2018 | 99.0 (98.4 to 99.4) | 91.7 (89.2 to 93.6) | 96.1 (94.7 to 97.2) | 79.4 (70.7 to 86.1) | 14% | 1 | 14% |
| 2019 | 98.8 (97.3 to 99.5) | 92.1 (89.9 to 93.8) | 95.4 (94.0 to 96.5) | 81.3 (74.1 to 86.9) | 8% | 1 | 12% |
| 2020 | 99.2 (98.7 to 99.5) | 91.9 (89.5 to 93.8) | 95.1 (93.1 to 96.5) | 83.8 (78.5 to 87.9) | 12% | 0 | 12% |
| 2021 | 98.4 (96.3 to 99.3) | 93.0 (90.9 to 94.6) | 96.4 (94.7 to 97.6) | 84.3 (78.5 to 88.8) | 8% | 2 | 15% |
| 2022 | 99.4 (99.1 to 99.5) | 93.4 (91.3 to 95.1) | 94.6 (92.1 to 96.3) | 80.6 (75.9 to 84.5) | 14% | 0 | 10% |
| 2023 | 98.8 (97.3 to 99.5) | 93.0 (90.4 to 94.9) | 94.7 (92.7 to 96.2) | 77.1 (71.7 to 81.8) | 13% | 0 | 10% |
| 2024 | 98.8 (97.3 to 99.5) | 93.6 (91.7 to 95.1) | 95.7 (94.1 to 97.0) | 79.7 (73.5 to 84.8) | 26% | 0 | 8% |
| 2025 | 99.0 (98.3 to 99.4) | 95.0 (93.8 to 96.1) | 96.3 (95.2 to 97.2) | 82.5 (76.7 to 87.1) | 38% | 0 | 3% |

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
| Multidisciplinary Digital Publishing Institute | 291 | 99.2 (98.1 to 99.7) | 98.5 (97.5 to 99.1) | 98.7 (98.4 to 99.0) | 95.7 (94.6 to 96.6) | 72.5 (66.6 to 77.6) |
| BioMed Central | 193 | 99.8 (99.7 to 99.8) | 96.9 (95.7 to 97.8) | 97.4 (96.4 to 98.2) | 97.8 (96.3 to 98.7) | 89.8 (86.6 to 92.3) |
| Nature Portfolio | 164 | 97.5 (97.2 to 97.7)* | 87.5 (85.9 to 88.9)* | 93.4 (90.7 to 95.4)* | 98.3 (96.0 to 99.3)* | 85.9 (78.1 to 91.2)* |
| Frontiers Media | 160 | 99.7 (99.6 to 99.8) | 97.2 (95.9 to 98.1) | 97.4 (96.7 to 97.9) | 98.8 (98.1 to 99.3) | 88.8 (84.4 to 92.1) |
| Public Library of Science | 126 | 99.8 (99.7 to 99.9)* | 89.5 (87.6 to 91.1)* | 97.4 (95.7 to 98.4)* | 98.8 (97.9 to 99.3)* | 83.5 (76.8 to 88.6)* |
| Elsevier BV | 121 | 98.4 (95.4 to 99.4) | 96.1 (94.0 to 97.5) | 95.5 (91.5 to 97.7) | 92.9 (86.7 to 96.4) | 78.3 (71.1 to 84.2) |
| Springer Science+Business Media | 99 | 98.1 (92.6 to 99.5) | 93.3 (89.8 to 95.7) | 95.6 (93.1 to 97.2) | 92.2 (84.1 to 96.3) | 78.5 (68.5 to 86.0) |
| Wiley | 96 | 98.2 (96.8 to 99.1) | 95.0 (93.0 to 96.5) | 95.2 (92.9 to 96.8) | 93.5 (88.3 to 96.4) | 83.7 (76.8 to 88.9) |
| Oxford University Press | 51 | 99.5 (99.4 to 99.6) | 90.9 (86.9 to 93.8) | 95.4 (92.3 to 97.3) | 97.9 (94.8 to 99.2) | 79.5 (63.2 to 89.7) |
| Hindawi Publishing Corporation | 44 | 99.1 (98.7 to 99.4) | 89.4 (84.4 to 92.9) | 99.3 (99.0 to 99.5) | 97.0 (93.8 to 98.6)* | 87.1 (80.5 to 91.8)* |
| American Chemical Society | 41 | 99.3 (99.0 to 99.5)* | 79.8 (76.2 to 83.0)* | 95.1 (91.9 to 97.1)* | 99.6 (99.2 to 99.8)* | 76.7 (58.0 to 88.7)* |
| Springer Nature | 36 | 99.6 (99.3 to 99.8) | 90.0 (84.4 to 93.7) | 92.7 (84.6 to 96.7) | 96.9 | 77.5 |
| BMJ | 35 | 99.3 (99.1 to 99.4)* | 86.7 (81.9 to 90.4)* | 96.4 (95.0 to 97.3)* | 97.7 (95.8 to 98.8)* | 87.5 (80.1 to 92.5)* |
| SAGE Publishing | 32 | 99.0 (98.5 to 99.4) | 96.9 (94.6 to 98.2) | 95.7 (91.9 to 97.7) | 97.1 | 83.7 |

Part of the low headings_found comes from headings that only the XML has.
On development papers most Nature Portfolio PDFs print no "Introduction",
the PDFs of PLOS say "Data Availability Statement" where the XML says "Data
Availability", and "Supplementary Material" is a heading that the XML adds
for ACS and BMJ. In the papers of the table the PDF lacks these in 128 of 164
(Nature Portfolio), 125 of 126 (PLOS), 36 of 41 (ACS) and 21 of 35 (BMJ).
Without eight headings of this kind, and with all headings of a publisher
counted together, headings_found goes from 86.5 to 92.2 (Nature Portfolio),
89.7 to 94.9 (PLOS), 79.8 to 84.5 (ACS) and 88.7 to 92.4 (BMJ). What is left
are mostly real errors, such as a heading of two lines that is cut after the
first.

## Journals seen before and others

"yes": other papers of the journal had been used to develop
the rules.

| journal seen before | papers | body_recall | headings_found | part_agreement | cells_found | cells_placed |
|---|---|---|---|---|---|---|
| yes | 1054 | 99.0 (98.4 to 99.4) | 93.7 (91.6 to 95.2) | 96.5 (95.3 to 97.4) | 97.2 (96.2 to 97.9) | 82.1 (79.1 to 84.8) |
| no | 946 | 98.9 (98.3 to 99.2) | 92.4 (91.3 to 93.5) | 94.4 (93.4 to 95.3) | 94.7 (92.8 to 96.1) | 80.4 (77.2 to 83.2) |

Part agreement is 2 points lower for journals not seen before
(interval of the difference 0.7 to 3.5), and so is the share of cells
found (0.6 to 4.3). For the other measures the interval of the difference
includes 0. The two groups also differ in
their publishers.

## By article type

The parts are those of a research article. Reviews and case reports are
shown to say what happens to other papers:

| article type | papers | body_recall | headings_found | part_agreement | methods_recall | methods_precision |
|---|---|---|---|---|---|---|
| research-article | 2000 | 99.0 (98.6 to 99.2) | 93.1 (92.0 to 94.0) | 95.5 (94.8 to 96.1) | 97.2 (96.3 to 97.9) | 94.5 (93.2 to 95.6) |
| review-article | 300 | 99.6 (99.4 to 99.6) | 95.6 (94.0 to 96.8) | 93.7 (91.2 to 95.6) | 93.0 (85.3 to 96.8) | 80.3 (66.9 to 89.2) |
| case-report | 300 | 99.4 (99.1 to 99.6) | 95.7 (92.5 to 97.5) | 86.8 (81.8 to 90.6) | 20.0 (11.7 to 31.9)* | 97.5 |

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
| seconds per paper | median 0.41, mean 0.46; 1 in 10 takes longer than 0.83 |
| seconds per page | 0.042 |
| computer | Intel Xeon at 2.10 GHz (4 cores, one used), Linux |

This computer was slower than the one that timed 0.3.0 (mean 0.39), though
of the same type. Side by side on 80 of the papers, 0.4.0 took 0.40 seconds
per paper and 0.3.0 took 0.42.

## Compared with release 0.3.0

The same papers and files, research articles; the difference is between the
two releases on the same papers, in points:

| measure | 0.3.0 | 0.4.0 | difference (95% interval) |
|---|---|---|---|
| body_recall | 99.0 | 98.9 | 0.0 (-0.1 to 0.1) |
| headings_found | 93.2 | 93.1 | -0.1 (-0.2 to 0.0) |
| part_agreement | 95.5 | 95.5 | 0.0 (0.0 to 0.0) |
| back matter, precision | 67.3 | 66.7 | -0.6 (-0.7 to -0.4) |
| tables_found | 99.0 | 98.8 | -0.2 (-0.5 to 0.1) |
| cells_found | 92.8 | 96.1 | 3.3 (2.2 to 4.4) |
| cells_placed | 69.0 | 81.3 | 12.4 (10.1 to 14.6) |
| grid_right | 75.5 | 84.0 | 8.6 (7.5 to 9.7) |

0.4.0 also reads some tables of the XML differently (CHANGELOG.md). With the
XML read by 0.4.0 and the PDF by 0.3.0, cells_placed is 71.3: about 2 of the
12 points come from the XML. Tables got better at every publisher of the
table above but Springer Nature (cells_placed 83.5 before). There the fall
comes from one of the 18 papers with tables, in which all cells are found
but none is placed any more; the other 17 are as before or better.

## Do the same with your own papers

    python corpus/draw_years.py SAMPLE --years 2016-2025 --seed 1 \
        --quota research-article=200 --quota review-article=30 --quota case-report=30 --n 3000
    methodtrace batch transparency SAMPLE/xml --sentences --tables --out XML_RUN
    methodtrace batch transparency SAMPLE/pdf --sentences --tables --out PDF_RUN
    python evaluation/pdf_xml_report.py SAMPLE/sample.csv XML_RUN PDF_RUN --out REPORT

OpenAlex changes, so the same seed gives another sample later; sample.csv
above names the papers and file versions used here.
