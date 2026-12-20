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
  the part before it, so their hits are dropped, unless the PDF's
  outline names the heading. Check with `--all-parts`.
- Known dictionary issue: "free codes were grouped into descriptive themes"
  gives stage 1 and stage 2 rows, and tool hits in it are `unassigned`.
- Known use error: "exported to EndNote, and duplicates were removed and
  then imported into Covidence" gives Covidence `reference_management`
  (it was the screening tool; the section heading says Screening): its
  own clause has no use word, so the nearest one in the sentence is
  taken.
- If a numbered heading is missed, later numbered sections are missed too
  (the order breaks). They stay in the part before them.
- PDFs with peer-review reports after the paper (F1000, Wellcome Open
  Research): when the reference list has no heading we find, its
  numbered entries read as numbered headings, and the reports'
  "Methods" headings can start a Methods part again.
- A back-matter heading set in the running text's font, without a stop
  ("Funding This study ..." all in one font), is not found: the
  statement stays in the section before it.
- Transparency profile (draft): English words only (a statement in
  Spanish or Portuguese is missed, and a "no funding" statement in
  those languages under a "Funding" section is counted as funding); a funder named in the acknowledgements
  without "funded" or "supported by" words and outside a "Funding"
  section is missed; a guideline whose name is misspelt ("PRIMSA") is
  missed; a Zenodo or figshare DOI given for code alone is also counted
  as data shared.
- Not done yet in the tool: OCR of scanned PDFs, figures and table
  images (only corpus/media_text.py, for checking; on hold, decision by
  the user, December 2026). Supplements are read (batch --supplements)
  but only as a flag for a person; XML supplements (Elsevier mmc1.xml)
  and images are not read (a PRISMA flow diagram given only as an image
  is missed), and the browser viewer shows supplement hits only for
  PRISMA (the item with `supplements: true`). PRISMA from supplements
  counts only with a checklist title, its printed source line or a
  figure caption (supplement_pattern): a checklist whose title is only
  in a picture or a page header that was not read is missed. The
  measured accuracy of PRISMA is from the text alone; PDF tables without a caption and without rules, and
  captionless tables when `pdf_reading.captionless_tables` is off
  (neither taken out of the text nor in tables.csv).
