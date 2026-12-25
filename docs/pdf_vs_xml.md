# PDF reading against the XML of the same papers

MethodTrace reads PDFs and JATS XML. Papers in the PubMed Central open
access subset come in both formats, so the PDF reader's output can be
compared with the XML reader's output on the same papers: the XML is
tagged by the publisher, so it stands in for the answer. This page gives
the results on one sample, as a guide to how much is lost when only the
PDF is at hand.

**These numbers are optimistic and are not a validation.** The PDF
rules were written and revised on these same papers
([development.md](architecture/development.md)), so PDF reading will
agree less with the XML on new papers. The XML is not a perfect answer
either: some publishers tag a part in an unusual way (a case report
tagged as methods, for example), and those disagreements count against
the PDF here. The numbers say how the two readers agree, not how
correct either is.

They were made with a development version of 0.3.0, before its last
changes to PDF headings and tables (see the CHANGELOG), so release 0.3.0
itself gives slightly other numbers. `corpus/draw_years.py` and
`evaluation/pdf_xml_report.py` are there to repeat the comparison on
papers that no rule was written with.

## Data and method

- Papers: the 2023 sample of rtransparency
  (https://github.com/choxos/rtransparency, `data-raw/benchmark/`), 1000
  papers from the PubMed Central open access subset. 956 have a PDF in
  the PMC AWS bucket (`pdf_url`); of these, 911 are in English by the
  article's declared language (`xml:lang`), the papers counted below.
  Publishers: Elsevier 168, Wiley 146, SAGE 93, Lippincott Williams &
  Wilkins 68, Frontiers 53, Springer Nature 34, Medknow 28, others 321.
- Tool: MethodTrace 0.3.0.dev0 (transparency profile 0.3.0.dev0;
  a version between 0.2.1 and 0.3.0),
  pypdfium2 5.14.0 and pypdf 6.17.0, default options, December 2026. Both formats read
  with

      methodtrace batch transparency FILES --sentences --tables --out RUN

- Structure: `evaluation/structure_vs_xml.py XML_RUN PDF_RUN` (its
  docstring defines each measure). Tables:
  `evaluation/tables_vs_xml.py XML_RUN/tables.csv PDF_RUN/tables.csv`.
  Items: each paper x item cell of `paper_item_table.csv` from the two
  runs.

## Text and parts

Shares per paper (median and mean over papers), then pooled over words.

| measure | what it is | median | mean |
|---|---|---|---|
| body_recall | running text of the XML found in the PDF text | 0.997 | 0.976 |
| body_precision | running text of the PDF found in the XML text | 0.982 | 0.966 |
| sentence_f1 | sentence ends at the same place (running text) | 1.000 | 0.978 |
| headings_found | XML section headings that are PDF headings too | 1.000 | 0.925 |
| part_agreement | words found in both with the same part | 0.977 | 0.892 |

| part (pooled over words) | recall | precision |
|---|---|---|
| methods | 0.921 | 0.880 |
| results | 0.969 | 0.894 |
| back matter | 0.728 | 0.668 |

Recall: XML words of the part that the PDF reader puts in the same
part; precision: PDF words of the part that the XML has in that part.
A phrase that stands in a text more than once is compared with all its
places.
A Methods part was found in both texts for 590 papers, in the XML only
for 31 and in the PDF only for 6.

The running text is almost all there: in 23 of 911 papers less than 90%
of the XML's running text was found in the PDF text (scanned pages,
text set as outlines, columns read out of order). Most of the
disagreement is about where a part starts and ends:

- Back matter (acknowledgements, funding, conflicts of interest, author
  contributions): of the words the PDF reader puts there, 67% are back
  matter in the XML too, 7% are the reference list and 4% table and
  figure text, read after a back-matter heading and before the next
  heading that changes the part; 18% are not in the XML text at all
  (page notes, licence and journal lines, lists of affiliations or
  abbreviations). Back-matter statements in
  the running-text font, run into the text, are often missed.
- Results and Methods: of the words the PDF reader puts in Results, 89%
  are Results in the XML, 3% are in a top-level section with another
  name (part "other" in the XML), which the PDF reader keeps in the part
  before it when it misses the heading or reads it as a subsection, and 2% are table and figure text
  the layout rules did not find. For Methods: 88%, 7% and 1%. Papers
  whose Methods heading is missed, or has an unusual name, keep the
  Methods text in the part before it.
- By publisher the shares vary widely: part_agreement has a median of
  0.99 for Wiley and Elsevier papers, 0.98 for Frontiers and 0.82 for
  the 24 papers of one weekly report journal, whose sections have no
  common names. Run `structure_vs_xml.py` with `--by` (a CSV with a
  publisher column) or `--pdf-group producer` to see your own papers'
  layouts.

## Tables

| measure | count | share |
|---|---|---|
| XML tables found in the PDF (by caption number) | 1651 of 1662 | 99% |
| XML body cells with the same text in a PDF cell of that table | 100264 of 109232 | 92% |
| ... with the same column heading and row label too | 80698 | 74% |
| XML cells inside a larger PDF cell (cells or rows joined) | 3875 | 4% |
| PDF body cells that are no XML cell of that table | 7304 of 115109 | 6% |
| Minus before a number, lost in the PDF cell with the same text | 34 of 4072 | 1% |
| Plus-minus sign, lost in the PDF cell with the same text | 1 of 3921 | 0% |

The comparison of texts leaves out signs, so lost signs are counted on
their own. Most signs that have no Unicode value in a PDF are read from
the names of their glyphs (docs/architecture/pdf.md). Those left are in
a few PDFs whose font does not say which sign a character is: "-0.67"
is read as "0.67". papers.csv counts such characters for each PDF
(`qc_lost_signs`); check the values of a paper where it is not 0.

Cell texts are mostly found, but the column heading of a cell is often
not the same: the PDF header may lack upper header rows (a heading that
spans several columns) or be empty, and row labels of grouped rows
differ. Some of it is the XML's doing: where a publisher tagged the
second row of a header ("n | %" under "Men | Women") as body, the cells
count as different although the PDF was read right. Values that depend
on the column heading (`values` in a profile) are therefore less
reliable from PDFs than from XML.

Leaving headings aside: a table's grid was counted as wrong when less
than 60% of the XML's neighbouring cells (side by side, or one above the
other) are neighbours in the PDF, and as right when 90% or more are
(tables with four body cells or more). `table_check` in tables.csv marks
the tables that look wrong from the PDF alone:

| grid | tables | marked |
|---|---|---|
| wrong (< 60%) | 205 | 89 (43%) |
| between | 244 | 33 (14%) |
| right (>= 90%) | 1186 | 46 (4%) |

So about half of the marked tables are wrong, and more than half of the
wrong ones have no mark: a table without a mark is not sure to be right.
The limits of the marks were set on these papers; on other papers they
may do a little better or worse.

## Transparency items

Paper x item cells of the transparency profile from the two formats
(911 papers):

| item | found in both | XML only | PDF only | same value | rate XML | rate PDF |
|---|---|---|---|---|---|---|
| coi | 857 | 0 | 1 | 0.999 | 0.941 | 0.942 |
| fund | 485 | 13 | 3 | 0.982 | 0.547 | 0.536 |
| reg | 62 | 0 | 0 | 1.000 | 0.068 | 0.068 |
| data | 138 | 1 | 7 | 0.991 | 0.153 | 0.159 |
| code | 30 | 0 | 0 | 1.000 | 0.033 | 0.033 |
| reporting | 62 | 1 | 0 | 0.999 | 0.069 | 0.068 |

These say how often the PDF route gives the same answer as the XML
route, not whether either answer is right (accuracy against hand-made
labels is measured separately, on papers the tool has not seen). The
funding statement is lost most often on PDFs: a Funding heading in the
running-text font (read as running text of the section before it) or a
funding note outside the page text. Using the PDF alone would lower the
funding rate by about 1 point on these papers; a correction from a
judged sample (`map --reference`, see [ppi_coverage.md](ppi_coverage.md))
removes that bias only if the judged papers are read from the same
format as the rest.
