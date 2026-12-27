# PDF reading against the XML of the same papers

MethodTrace reads PDFs and JATS XML. Papers in the PubMed Central open
access subset come in both formats, so the PDF reader's output can be
compared with the XML reader's output on the same papers: the XML is
tagged by the publisher, so it stands in for the answer. This page gives
the results on a random sample of 2600 papers that were not used to write
the rules, read with release 0.3.0. Release 0.4.0 reads headings and
tables differently, in the PDF and, for some tables, in the XML
(CHANGELOG.md); it has not been measured on these papers.

In short, for research articles: the running text is almost all there
(99%), most headings are found (93%), and 95% of the words are in the
same part. Tables are the weak point: 93% of the cells have the same
text, but only 69% also have the same column heading and row label.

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
  2026), and no rule was changed on it.
- Tool: MethodTrace 0.3.0 from PyPI, pypdfium2 5.16.0, pypdf 7.4.2,
  Python 3.13.18, default options. Both formats read with

      methodtrace batch transparency FILES --sentences --tables --out RUN

- Measures: `evaluation/pdf_xml_report.py`, which uses
  `structure_vs_xml.py` and `tables_vs_xml.py` (their docstrings define
  each measure). One paper has a PDF without text; it counts as a paper
  of which nothing was found.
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
| body_recall | running text of the XML found in the PDF text | 99.7 | 99.0 (98.6 to 99.3) |
| body_precision | running text of the PDF found in the XML text | 98.0 | 97.0 (96.7 to 97.3) |
| sentence_f1 | sentence ends at the same place (running text) | 100.0 | 99.3 (99.0 to 99.4) |
| headings_found | XML section headings that are PDF headings too | 96.6 | 93.2 (92.1 to 94.1) |
| part_agreement | words found in both with the same part | 98.9 | 95.5 (94.8 to 96.1) |

Pooled over words:

| part (pooled over words) | recall | precision |
|---|---|---|
| methods | 97.3 (96.4 to 98.0) | 94.3 (93.0 to 95.4) |
| results | 98.6 (98.2 to 99.0) | 92.1 (91.0 to 93.1) |
| back matter | 80.6 (76.6 to 84.0) | 67.3 (60.9 to 73.1) |

Recall: XML words of the part that the PDF reader puts in the same
part; precision: PDF words of the part that the XML has in that part.
A phrase that stands in a text more than once is compared with all its
places.

In 14 of the 2000 papers less than 90% of the XML's running text was
found in the PDF text. In 201 papers less than 90% of the words are in
the same part. A Methods part was found in both texts for 1853 papers,
in the XML only for 13 and in the PDF only for 3.

Back matter (acknowledgements, funding, conflicts of interest, author
contributions) agrees least. Of the words the PDF reader puts there, 67%
are back matter in the XML too and 23% are not in the XML text at all
(such as page notes, licence and journal lines); 3% are the reference
list and 2% table and figure text. Of the words it puts in Results, 92%
are Results in the XML, 3% are table and figure text and 2% are not in
the XML; for Methods, 94% are Methods, 2% are in a part with another
name and 2% are not in the XML.

## Tables

| measure | what it is | share (95% interval) |
|---|---|---|
| tables_found | XML tables found in the PDF (by caption number) | 99.0 (98.3 to 99.4) |
| cells_found | XML body cells with the same text in a PDF cell of that table | 92.8 (91.3 to 94.0) |
| cells_placed | ... with the same column heading and row label too | 69.0 (65.9 to 71.9) |
| grid_right | tables whose grid is right (below) | 75.5 (73.3 to 77.5) |

Pooled over cells, or over tables for the first and last line. In all,
4637 of 4673 tables were found; 3% of the XML cells in them are inside a
larger PDF cell (cells or rows joined), and 6% of the PDF body cells are
no XML cell of that table.

Cell texts are mostly found, but the column heading or row label of a
cell is often not the same: the PDF header may lack upper header rows (a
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
| minus before a number | 48 of 8663 cells (0.6%) | 16 |
| plus-minus | 371 of 16517 cells (2.2%) | 9 |
| less than, at most, at least | 239 of 6673 cells (3.6%) | 26 |

They are in few papers, but where a font does not say which sign a
character is, a whole table can lose them ("-0.67" is read as "0.67").
`qc_lost_signs` in papers.csv counts characters without a Unicode value
that stand where a sign may be. It does not catch every case: it is 0
for 10 of these 16 papers with a lost minus, for 6 of the 9 with a lost
plus-minus and for 13 of the 26 with a lost comparison sign. Check
values taken from PDF tables against the PDF.

**Grid.** Leaving headings aside: a table's grid was counted as wrong
when less than 60% of the XML's neighbouring cells (side by side, or one
above the other) are neighbours in the PDF, and as right when 90% or
more are (tables with four body cells or more). `table_check` in
tables.csv marks the tables that look wrong from the PDF alone:

| grid | tables | marked |
|---|---|---|
| wrong (< 60%) | 482 | 158 (33%) |
| between | 653 | 117 (18%) |
| right (>= 90%) | 3494 | 167 (5%) |

So about a third of the marked tables are wrong, and two thirds of the
wrong ones have no mark: a table without a mark is not sure to be right.

**Tagged PDFs.** A tagged PDF may say itself which text is a table cell,
and the reader uses that where it can:

| tagged | signs lost | papers with tables | tables_found | cells_found | cells_placed | grid_right | minus signs lost |
|---|---|---|---|---|---|---|---|
| yes | no | 229 | 98.7 (97.0 to 99.4) | 89.3 (83.3 to 93.3) | 71.3 (62.9 to 78.4) | 81.9 (76.5 to 86.2) | 3 of 1065 |
| yes | yes | 12 | 100.0 | 79.8 | 70.8 | 78.5 | 7 of 37 |
| no | no | 1039 | 99.2 (98.6 to 99.6) | 93.9 (93.0 to 94.7) | 68.3 (64.5 to 71.9) | 74.7 (72.3 to 77.0) | 11 of 6451 |
| no | yes | 155 | 98.2 (90.5 to 99.7) | 93.3 (89.9 to 95.7) | 68.8 (61.0 to 75.7) | 68.6 (61.7 to 74.8) | 27 of 1110 |

"Signs lost" here is a paper with `qc_lost_signs` above 0. Only 12 tagged
PDFs with tables have lost signs, too few to say more.

## Transparency items

| item | rate from XML | rate from PDF | PDF minus XML (points) | found in the PDF, if in the XML | found in the XML, if in the PDF |
|---|---|---|---|---|---|
| coi | 94.7 | 94.8 | 0.1 (-1.0 to 1.2) | 99.5 (99.0 to 99.7) | 99.4 (97.3 to 99.9) |
| fund | 74.5 | 71.8 | -2.7 (-3.8 to -1.6) | 95.6 (94.0 to 96.7) | 99.2 (98.4 to 99.5) |
| reg | 6.4 | 6.3 | -0.1 (-0.2 to 0.1) | 98.9 (94.0 to 99.8) | 100.0 (95.8 to 100.0) |
| data | 30.3 | 31.2 | 0.9 (0.0 to 1.8) | 99.5 (98.3 to 99.9) | 96.6 (92.5 to 98.5) |
| code | 4.4 | 4.4 | 0.1 (-0.1 to 0.2) | 100.0 (93.1 to 100.0) | 98.4 (91.1 to 99.7) |
| reporting | 6.8 | 7.0 | 0.3 (-0.1 to 0.7) | 99.0 (94.2 to 99.8) | 95.1 (87.5 to 98.2) |

These say how often the PDF gives the same answer as the XML, not
whether either answer is right. Funding is the item PDFs miss most: from
PDFs alone its rate is 2.7 points lower. A correction from a judged
sample (`map --reference`, see [ppi_coverage.md](ppi_coverage.md))
removes such a bias only if the judged papers are read from the same
format as the rest.

## By year

200 research articles a year:

| year | body_recall | headings_found | part_agreement | cells_placed | tagged PDFs | flagged by the QC | PDFs with signs lost |
|---|---|---|---|---|---|---|---|
| 2016 | 99.2 (98.4 to 99.6) | 92.8 (90.5 to 94.6) | 95.6 (93.7 to 96.9) | 71.9 (65.8 to 77.4) | 17% | 0 | 10% |
| 2017 | 99.1 (98.6 to 99.4) | 91.1 (89.0 to 92.8) | 94.9 (92.6 to 96.5) | 69.3 (61.1 to 76.4) | 16% | 1 | 12% |
| 2018 | 99.0 (98.4 to 99.4) | 91.9 (89.5 to 93.9) | 96.1 (94.7 to 97.2) | 67.7 (59.6 to 74.8) | 14% | 2 | 16% |
| 2019 | 98.8 (97.3 to 99.5) | 92.1 (89.9 to 93.9) | 95.3 (93.9 to 96.5) | 69.9 (60.4 to 77.9) | 8% | 2 | 14% |
| 2020 | 99.1 (98.7 to 99.4) | 92.0 (89.6 to 93.9) | 95.2 (93.3 to 96.6) | 71.0 (62.8 to 78.0) | 12% | 0 | 12% |
| 2021 | 98.9 (97.4 to 99.5) | 93.4 (91.6 to 94.9) | 96.4 (94.7 to 97.6) | 70.3 (62.4 to 77.1) | 8% | 1 | 16% |
| 2022 | 99.3 (99.1 to 99.5) | 93.5 (91.4 to 95.1) | 94.6 (92.1 to 96.3) | 69.7 (63.7 to 75.1) | 14% | 0 | 12% |
| 2023 | 98.8 (97.3 to 99.5) | 93.1 (90.5 to 95.0) | 94.8 (92.8 to 96.3) | 65.7 (55.9 to 74.3) | 13% | 0 | 12% |
| 2024 | 98.8 (97.3 to 99.5) | 93.6 (91.6 to 95.1) | 95.7 (94.0 to 96.9) | 69.1 (60.1 to 76.8) | 26% | 0 | 9% |
| 2025 | 98.9 (98.3 to 99.3) | 95.1 (93.8 to 96.1) | 96.2 (95.1 to 97.1) | 67.6 (58.9 to 75.3) | 38% | 0 | 4% |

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
| Multidisciplinary Digital Publishing Institute | 291 | 99.5 (99.5 to 99.6) | 98.9 (98.5 to 99.1) | 98.7 (98.4 to 99.0) | 93.6 (92.0 to 94.9) | 59.0 (51.8 to 65.9) |
| BioMed Central | 193 | 99.7 (99.7 to 99.8) | 96.9 (95.7 to 97.8) | 97.4 (96.4 to 98.2) | 95.2 (93.1 to 96.7) | 80.0 (74.6 to 84.5) |
| Nature Portfolio | 164 | 97.4 (97.2 to 97.7)* | 87.5 (85.9 to 88.9)* | 93.4 (90.6 to 95.3)* | 85.6 (72.2 to 93.2)* | 64.7 (48.7 to 78.0)* |
| Frontiers Media | 160 | 99.7 (99.6 to 99.8) | 97.2 (95.9 to 98.1) | 97.4 (96.7 to 98.0) | 96.6 (93.9 to 98.1) | 79.4 (74.0 to 83.9) |
| Public Library of Science | 126 | 99.8 (99.7 to 99.9)* | 89.5 (87.6 to 91.1)* | 97.4 (95.7 to 98.4)* | 94.9 (89.7 to 97.5)* | 73.2 (64.7 to 80.4)* |
| Elsevier BV | 121 | 98.3 (95.4 to 99.4) | 96.1 (93.9 to 97.5) | 95.7 (91.6 to 97.8) | 89.4 (80.9 to 94.4) | 68.4 (59.7 to 75.9) |
| Springer Science+Business Media | 99 | 98.1 (92.6 to 99.5) | 93.3 (89.8 to 95.7) | 95.6 (93.1 to 97.2) | 88.3 (80.5 to 93.3) | 70.4 (59.4 to 79.5) |
| Wiley | 96 | 98.2 (96.7 to 99.0) | 95.0 (93.0 to 96.5) | 94.9 (92.6 to 96.5) | 88.4 (82.0 to 92.8) | 71.3 (62.1 to 79.1) |
| Oxford University Press | 51 | 99.5 (99.3 to 99.6) | 90.9 (86.9 to 93.8) | 95.3 (92.2 to 97.2) | 96.2 (92.8 to 98.0) | 77.0 (59.9 to 88.2) |
| Hindawi Publishing Corporation | 44 | 99.1 (98.7 to 99.4) | 89.4 (84.4 to 92.9) | 99.3 (99.1 to 99.5) | 96.6 (93.3 to 98.3)* | 78.5 (68.5 to 86.0)* |
| American Chemical Society | 41 | 99.3 (99.0 to 99.5)* | 79.8 (76.2 to 83.0)* | 95.2 (92.0 to 97.1)* | 82.6 | 34.4 |
| Springer Nature | 36 | 99.6 (99.2 to 99.7) | 90.0 (84.4 to 93.7) | 92.6 (84.6 to 96.6) | 96.5 | 83.5 |
| BMJ | 35 | 99.3 (99.1 to 99.4)* | 86.9 (82.3 to 90.4)* | 96.6 (95.4 to 97.6)* | 96.9 (94.2 to 98.4)* | 80.9 (69.4 to 88.8)* |
| SAGE Publishing | 32 | 98.8 (98.3 to 99.2) | 97.2 (95.0 to 98.5) | 95.5 (91.7 to 97.6) | 95.7 | 56.1 |

## Journals seen before and others

"yes": other papers of the journal had been used to develop
the rules.

| journal seen before | papers | body_recall | headings_found | part_agreement | cells_found | cells_placed |
|---|---|---|---|---|---|---|
| yes | 1054 | 99.0 (98.4 to 99.4) | 93.7 (91.7 to 95.2) | 96.4 (95.3 to 97.3) | 93.5 (91.4 to 95.1) | 68.3 (63.7 to 72.6) |
| no | 946 | 98.9 (98.5 to 99.3) | 92.7 (91.5 to 93.7) | 94.5 (93.4 to 95.3) | 91.9 (89.7 to 93.6) | 69.9 (65.8 to 73.6) |

Part agreement is 2 points lower for journals not seen before
(interval of the difference 0.6 to 3.4). For the other measures the
interval of the difference includes 0. The two groups also differ in
their publishers.

## By article type

The parts are those of a research article. Reviews and case reports are
shown to say what happens to other papers:

| article type | papers | body_recall | headings_found | part_agreement | methods_recall | methods_precision |
|---|---|---|---|---|---|---|
| research-article | 2000 | 99.0 (98.6 to 99.3) | 93.2 (92.1 to 94.1) | 95.5 (94.8 to 96.1) | 97.3 (96.4 to 98.0) | 94.3 (93.0 to 95.4) |
| review-article | 300 | 99.5 (99.4 to 99.6) | 95.7 (94.1 to 96.9) | 93.5 (91.0 to 95.3) | 93.0 (85.3 to 96.8) | 79.5 (66.4 to 88.4) |
| case-report | 300 | 99.3 (99.0 to 99.5) | 95.9 (92.6 to 97.7) | 86.8 (81.8 to 90.6) | 20.0 (11.7 to 31.9)* | 97.3 |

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
| seconds per paper | median 0.35, mean 0.39; 1 in 10 takes longer than 0.67 |
| seconds per page | 0.035 |
| computer | Intel Xeon at 2.10 GHz (4 cores, one used), Linux |

## Do the same with your own papers

    python corpus/draw_years.py SAMPLE --years 2016-2025 --seed 1 \
        --quota research-article=200 --quota review-article=30 --quota case-report=30 --n 3000
    methodtrace batch transparency SAMPLE/xml --sentences --tables --out XML_RUN
    methodtrace batch transparency SAMPLE/pdf --sentences --tables --out PDF_RUN
    python evaluation/pdf_xml_report.py SAMPLE/sample.csv XML_RUN PDF_RUN --out REPORT

OpenAlex changes, so the same seed gives another sample later; sample.csv
above names the papers and file versions used here.
