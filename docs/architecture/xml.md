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
  sec-type (ack, contrib-info, ref-list): handled. Tested with made-up
  papers (`tests/test_xml.py`) and one real file (Thomas & Harden 2008 from
  Europe PMC). XML now comes from Europe PMC (www.ebi.ac.uk) or the PMC
  AWS bucket, both reachable from the cloud environment.
