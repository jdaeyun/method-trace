# How the tool is evaluated

The tool is judged item by item, not as a whole: what matters is how
often each item's 1 / 0 agrees with a person who read the paper.

- **Reference standard.** A person reads each paper in the sample and
  records, for every item, whether the Methods report it (a workbook
  made by `methodtrace workbook`, one row per paper and item, with the
  evidence). For tool items the person also records where the use was
  given (`stated` or `context`) and does not guess a use the paper does
  not give. The tool is frozen before the comparison.
- **Measures.** For each item: sensitivity (Se, recall), specificity
  (Sp) and positive predictive value (PPV, precision), with
  `methodtrace compare`. Disagreements are listed one by one, with the
  evidence sentences, so each can be traced to its cause.
- **No cut-offs.** Se, Sp and PPV are given for every item with 95%
  intervals (`item_accuracy.csv`), and no item is passed or failed by
  them: whether an item's 1 / 0 may be used for single papers depends on
  the use. A few items are always decided by a person
  (`person_decides`): the tool only shows the evidence.
- **Correction.** The rates of a map can be corrected with a random
  sample of the mapped papers judged by a person (PPI++), which does not
  rest on the tool being accurate. Without such a sample they can be corrected for
  the measured Se and Sp (Rogan-Gladen). Details: [rates.md](rates.md).
- **Tuning and evaluation papers are kept apart.** The transparency
  rules were developed on a sample of 1000 open access papers of 2023
  (labels made for another tool, rtransparency, whose definitions differ
  from ours in places), so the numbers on those papers are optimistic. The evaluation is on a
  blind sample of 2025 papers, being labelled now: the tool is not run on
  them before the labels are complete. The results will be published with
  that evaluation; until then no accuracy is claimed. The thematic synthesis rules were written
  on 145 annotated papers from 2010-2020 (two rounds with a frozen tool,
  after which the rules were revised on those papers too), so there is no
  accuracy to report for them either.
- **PDF reading is compared with XML.** Papers in PubMed Central's
  open access subset come as both XML (with tagged sections) and PDF. On
  such papers the XML stands in for the answer: the PDF reader's text, parts and sentences are compared with the
  XML reader's (`evaluation/structure_vs_xml.py`), the PDF rules are
  changed where they disagree. This was done on qualitative evidence syntheses
  (thematic synthesis), studies that emulate a target trial, and a
  sample of 1000 open access papers of 2023 in PubMed Central. How well
  the PDF reader agrees with the XML on 2600 other papers of 2016 to 2025
  (text, parts, headings, table cells and the transparency items):
  [pdf_vs_xml.md](pdf_vs_xml.md).
  GROBID, Docling and PyMuPDF4LLM on 200 of these papers, and which tool
  suits which work: [pdf_tools.md](pdf_tools.md).
- **PDF reading is also compared with papers set from their LaTeX source**: the same four tools on 100 papers from arXiv, of
  five fields, and on single tables: [pdf_tools_arxiv.md](pdf_tools_arxiv.md). How well it works on PDFs of journals
  that are not in PubMed Central has not been measured.

To repeat the development checks on your own annotated papers, see
[Check a rule change on your check sets](architecture/development.md#check-a-rule-change-on-your-check-sets).
