# Known limits

What the tool gets wrong or does not do yet. Check with `--all-parts`
when a paper looks wrong.

- Known PDF reading issues: "navigator-provider" and "anti-inflammatory"
  lose their hyphen; title, authors and affiliations on page 1 are mixed
  together; inline headings ("Theme 1: ... The first theme") are split off
  only when the heading is in another font than the text after it; an
  abstract with "Methods" on its own line counts as the Methods part
  unless the paper's part-heading style is found (see pdf.md).
  Papers whose Methods heading has an unusual name ("Review approach") stay in
  the part before it, so their hits are dropped. The PDF's outline does
  not change this: it helps find a heading, but the part still follows
  the heading's name (a methods-like name starts the Methods part; see
  pdf.md). Check with `--all-parts`.
- Known dictionary issue (the draft `tests/profiles/thematic_synthesis.yaml`): "free codes were grouped into descriptive themes"
  gives stage 1 and stage 2 rows, and tool hits in it are `unassigned`.
- Known use error (the same draft): "exported to EndNote, and duplicates were removed and
  then imported into Covidence" gives Covidence `reference_management`
  (it was the screening tool; the section heading says Screening): its
  own clause has no use word, so the nearest one in the sentence is
  taken.
- If a numbered heading is missed, later numbered sections are missed too
  (the order breaks). They stay in the part before them.
  `pdf_reading.heading_numbers` (numbered headings chosen for the
  whole paper, on by default) mends this where the paper has a chain of
  numbered headings.
- PDFs with peer-review reports after the paper (F1000, Wellcome Open
  Research): "References" of the paper, before the reports, is not
  taken as the reference list when a report has a heading such as
  "Methods" after it; its numbered entries then read as numbered
  headings, and the reports' "Methods" headings can start a Methods
  part again.
- A reference list without a heading the reader knows is found only if
  its entries are numbered: author-year lists under another name
  ("Referencias") stay in the part before them.
- A back-matter heading set in the running text's font, without a stop
  ("Funding This study ..." all in one font), is not found: the
  statement stays in the section before it.
- Transparency profile (draft): English words only (a statement in
  Spanish or Portuguese is missed, and a "no funding" statement in
  those languages under a "Funding" section is counted as funding); a
  funder named in the acknowledgements without words such as "funded",
  "supported by" or "thanks ... for a grant", outside a "Funding"
  section, is missed; a funder that the publisher's XML names in its
  metadata only (`award-group`) is found in the XML and not in the PDF,
  whose text does not say it; a registry number given only in the discussion, without words of
  registration, is missed; a guideline whose name is misspelt ("PRIMSA") is
  missed; a Zenodo or figshare DOI given alone, with no words on what
  it holds and outside a section on code, is counted as data shared
  even when it holds only code; the data of others are told by words such
  as "in the cited publications" and by the names of some large public databases
  (UK Biobank, TCGA, NHANES, MIMIC, SEER, ...), so those of another database count as
  data shared when they stand in a data availability statement.
  Words for the thing itself, where it is not about the paper, count: "conflicts of interest between parents and schools",
  "we noted whether each trial had a statement on competing interests", "few of the included trials followed the CONSORT statement". Missed:
  a trial number without words of registration near it ("a secondary analysis of the LAMP trial (NCT01234567)"), data that "can be downloaded
  from" an address, and scripts "given in Supplementary File 2" outside a section on code. Such errors are what the
  judged sample corrects in the rates (docs/rates.md); a rule is added only for an error seen in more than one paper.
- Not done yet in the tool: OCR of scanned PDFs, figures and table
  images (only corpus/media_text.py, for checking; on hold).
- Supplements (batch --supplements): for most items a supplement hit
  is only a flag for a person (in_supplement, supplement_evidence);
  only the items with `supplements: true` count it, and only these show
  supplement hits in the browser viewer. They count only with a
  checklist title, a printed source line or a figure caption
  (supplement_pattern): a checklist whose title is only in a picture
  or in a page header that was not read is missed. XML supplements
  (Elsevier mmc1.xml) and images are not read (a PRISMA flow diagram
  given only as an image is missed).
- In some PDFs a minus, plus-minus or comparison sign has no usable
  Unicode value. It is read from its glyph name where the font is known
  (`src/pdf_signs.py`), and else by its shape (`src/pdf_shapes.py`: minus,
  = + ± × < > ≤ ≥). Where neither tells, the number is read without it
  ("0.67" for "-0.67"), and papers.csv counts it (reading_lost_signs). A sign
  read as another character ("$" for a minus, "¼" for "=") is corrected
  only in the fonts of `MISREAD` there and, by its shape, in fonts with few
  letters, and is not counted. A Greek
  letter that its font gives as a Latin one ("a" for "α") is corrected
  only in the fonts of `GREEK` there, the mu ("5 mm" for "5 μm") in other
  fonts too; nothing in papers.csv says where one was missed. A font
  without any Unicode values is read when its glyph numbers follow the
  standard order and running text in it, or in a font of its family,
  shows this; other such fonts stay unreadable (reading_unmapped_chars).
- PDF tables: values in brackets on a line of their own under other
  values are read as part of the cell above ("0.99" / "(0.89-1.10)"). A
  few papers mean a row of its own, and the XML has it so.
- PDF tables without a caption and without rules (except the part of a
  table continued at the top of the next page, found by its small
  letters) are neither taken out of the text nor in tables.csv.
