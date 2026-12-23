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
correct either is. They hold for this version of the tool only.

## Data and method

- Papers: the 2023 sample of rtransparency
  (https://github.com/choxos/rtransparency, `data-raw/benchmark/`), 1000
  papers from the PubMed Central open access subset. 956 have a PDF in
  the PMC AWS bucket (`pdf_url`); of these, 911 are in English by the
  article's declared language (`xml:lang`), the papers counted below.
  Publishers: Elsevier 168, Wiley 146, SAGE 93, Lippincott Williams &
  Wilkins 68, Frontiers 53, Springer Nature 34, Medknow 28, others 321.
- Tool: MethodTrace 0.3.0.dev0 (transparency profile 0.3.0.dev0),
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
| body_recall | running text of the XML found in the PDF text | 0.997 | 0.972 |
| body_precision | running text of the PDF found in the XML text | 0.980 | 0.963 |
| sentence_f1 | sentence ends at the same place (running text) | 1.000 | 0.968 |
| headings_found | XML section headings that are PDF headings too | 0.941 | 0.868 |
| part_agreement | words found in both with the same part | 0.882 | 0.771 |

| part (pooled over words) | recall | precision |
|---|---|---|
| methods | 0.866 | 0.816 |
| results | 0.937 | 0.748 |
| back matter | 0.669 | 0.523 |

Recall: XML words of the part that the PDF reader puts in the same
part; precision: PDF words of the part that the XML has in that part.
A Methods part was found in both texts for 579 papers, in the XML only
for 39 and in the PDF only for 9.

The running text is almost all there: in 28 of 911 papers less than 90%
of the XML's running text was found in the PDF text (scanned pages,
text set as outlines, columns read out of order). Most of the
disagreement is about where a part starts and ends:

- Back matter (acknowledgements, funding, conflicts of interest, author
  contributions): of the words the PDF reader puts there, 54% are back
  matter in the XML too, 11% are the reference list and 6% table and
  figure text, read after a back-matter heading and before the next
  heading that changes the part; 17% are not in the XML text at all
  (page notes, licence and journal lines). Back-matter statements in
  the running-text font, run into the text, are often missed.
- Results and Methods: of the words the PDF reader puts in Results, 77%
  are Results in the XML, 9% are in a top-level section with another
  name (part "other" in the XML), which the PDF reader keeps in the part
  before it when it misses the heading or reads it as a subsection, and 5% are table and figure text
  the layout rules did not find. For Methods: 83%, 7% and 2%. Papers
  whose Methods heading is missed, or has an unusual name, keep the
  Methods text in the part before it.
- By publisher the shares vary widely: part_agreement has a median of
  0.94 for Frontiers papers, 0.93 for Elsevier, 0.87 for Wiley and 0.46 for
  the 24 papers of one weekly report journal, whose sections have no
  common names. Run `structure_vs_xml.py` with `--by` (a CSV with a
  publisher column) or `--pdf-group producer` to see your own papers'
  layouts.

## Tables

| measure | count | share |
|---|---|---|
| XML tables found in the PDF (by caption number) | 1552 of 1630 | 95% |
| XML body cells with the same text in a PDF cell of that table | 88662 of 103348 | 86% |
| ... with the same column heading and row label too | 50947 | 49% |
| XML cells inside a larger PDF cell (cells or rows joined) | 6665 | 6% |
| PDF body cells that are no XML cell of that table | 10614 of 106221 | 10% |
| Minus before a number, lost in the PDF cell with the same text | 39 of 3661 | 1% |
| Plus-minus sign, lost in the PDF cell with the same text | 1 of 3637 | 0% |

The comparison of texts leaves out signs, so lost signs are counted on
their own. Most signs that have no Unicode value in a PDF are read from
the names of their glyphs (docs/architecture/pdf.md). Those left are in
a few PDFs whose font does not say which sign a character is: "-0.67"
is read as "0.67". papers.csv counts such characters for each PDF
(`qc_lost_signs`); check the values of a paper where it is not 0.

Cell texts are mostly found, but the column heading of a cell is often
not the same: the PDF header may lack upper header rows (a heading that
spans several columns) or be empty, and row labels of grouped rows
differ. Values that depend on the column heading (`values` in a
profile) are therefore less reliable from PDFs than from XML.

## Transparency items

Paper x item cells of the transparency profile from the two formats
(911 papers):

| item | found in both | XML only | PDF only | same value | rate XML | rate PDF |
|---|---|---|---|---|---|---|
| coi | 855 | 2 | 1 | 0.997 | 0.941 | 0.940 |
| fund | 467 | 34 | 8 | 0.954 | 0.550 | 0.521 |
| reg | 61 | 1 | 1 | 0.998 | 0.068 | 0.068 |
| data | 132 | 7 | 5 | 0.987 | 0.153 | 0.150 |
| code | 28 | 2 | 1 | 0.997 | 0.033 | 0.032 |
| reporting | 61 | 2 | 0 | 0.998 | 0.069 | 0.067 |

These say how often the PDF route gives the same answer as the XML
route, not whether either answer is right (accuracy against hand-made
labels is measured separately, on papers the tool has not seen). The
funding statement is lost most often on PDFs: a Funding heading in the
running-text font (read as running text of the section before it) or a
funding note outside the page text. Using the PDF alone would lower the
funding rate by about 3 points on these papers; a correction from a
judged sample (`map --ppi`, see [ppi_coverage.md](ppi_coverage.md))
removes that bias only if the judged papers are read from the same
format as the rest.
