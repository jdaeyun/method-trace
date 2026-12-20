# Reading JATS XML

`src/xml_text.py`: the same output as the PDF reader ([pdf.md](pdf.md)).

- `src/xml_text.py`: reads JATS XML (PubMed Central and publishers) with the
  standard library only, and gives the same output as pdf_text (page is
  empty). `parse_xml` refuses a file whose DOCTYPE declares entities
  (ET.ParseError, "not readable as XML"): nested entities can fill the
  memory with an older expat, and JATS papers declare none. expat reads
  the prolog itself for this (an EntityDeclHandler, stopping at the root
  element), so a comment with "]>" in the DOCTYPE or a UTF-16 file
  cannot hide a declaration; the
  supplement readers use it for the XML inside docx / pptx / xlsx. Tags are matched without their namespace, so publisher files with
  a default namespace work. Block elements (p, title, caption, cells, and
  `<break/>`) get a space around their text, so "</p><p>" does not join
  two sentences and words on two lines of a cell stay apart (break:
  December 2026; on the check sets only context texts and 322 table
  cells changed, no hit). Parts come from the XML: sec-type if given, else the section
  title (same rules as for PDF: common names, methods-like names). A
  top-level section with another name is "other"; a methods-like
  subsection in introduction / other / unknown starts methods. Headings in
  the abstract and the back matter do not change the part. Article title
  is part "title". Tables and figures (also those inside a paragraph) go
  to tables_figures: caption, then one row per table row (a table nested
  in a cell is read once, as that cell's text; rows and keywords get the
  same hyphen normalising as the text, December 2026). References: one
  row per reference. Europe PMC puts the back matter in the body with
  sec-type (ack, contrib-info, ref-list): handled. Statements kept in the
  front matter are read as back matter (`front_statements`, December
  2026; before, only the authors' contributions): every `<author-notes>`
  footnote (section: its title, else the name of its statement type,
  else its fn-type),
  the `<funding-group>`, also inside a JATS 1.3 `<support-group>`
  (section "Funding": the funding statement and
  each award group's funder and award id, with spaces between them), a
  `<custom-meta>` whose value has at least two words (PLOS "Data
  Availability", "None declared."; flags such as "OPEN-ACCESS: TRUE"
  are left out; four words before review 10) and
  `<notes>` in `<front>`; a custom-meta statement already given in the
  front notes is read once. Footnotes and notes without a title (or
  with an empty `<title/>`), in the front and the back, are read under the name of their fn-type or
  notes-type when it is a statement type (STATEMENT_TYPES:
  COI-statement and conflict -> "Competing interests",
  financial-disclosure, supported-by and funding-information ->
  "Funding", data-availability -> "Data availability", ...; review 10,
  December 2026): before, a back footnote was read under "fn-group".
  The address of an `<ext-link>` whose text is not the address, and
  the captions of `<supplementary-material>`, are not read: both were
  tried on the transparency development set and found nothing more. A funder's `<institution-id>` (a registry
  DOI before its name) is not text. On the check sets no cell or row
  changed; on the TTE tuning papers one code_or_data_available cell
  0 -> 1 (a PLOS data availability statement). Tested with made-up
  papers (`tests/test_xml.py`) and one real file (Thomas & Harden 2008 from
  Europe PMC). XML now comes from Europe PMC (www.ebi.ac.uk) or the PMC
  AWS bucket, both reachable from the cloud environment.
