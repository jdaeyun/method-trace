# Reading JATS XML

`src/xml_text.py` reads JATS XML (PubMed Central and publishers) with
the standard library only, and gives the same output as the PDF reader
([pdf.md](pdf.md), `pdf_text`), with the page left empty. XML comes
from Europe PMC (www.ebi.ac.uk) or the PMC AWS bucket (see the corpus
scripts in [development.md](development.md)).

## Parsing

- `parse_xml` refuses a file whose DOCTYPE declares entities
  (ET.ParseError, "not readable as XML"): nested entities can fill the
  memory with an older expat, and JATS papers declare none. expat reads
  the prolog itself for this (an EntityDeclHandler, stopping at the root
  element), so a comment with "]>" in the DOCTYPE or a UTF-16 file
  cannot hide a declaration. The supplement readers use it for the XML
  inside docx / pptx / xlsx.
- Tags are matched without their namespace, so publisher files with a
  default namespace work.
- Block elements (p, title, caption, cells, and `<break/>`) get a space
  around their text, so "</p><p>" does not join two sentences and words
  on two lines of a cell stay apart.

## Parts and sections

- Parts come from the XML: sec-type if given, else the section title
  (same rules as for PDF: common names, methods-like names), without
  a number or a stop written into it ("3. Results", "Methods:"). A
  top-level section with another name is "other"; a methods-like
  subsection in introduction / other / unknown starts methods, and the sections
  after it go on in them; a back-matter subsection there ("Additional file") ends with itself.
- Headings in the abstract and the back matter do not change the part.
  The article title is part "title".
- A box (`<boxed-text>`, `box`) is running text of the part that it stands
  in, as in the PDF reader. Its label and title are a heading, and the
  section until the box ends. Paragraphs in its `<caption>` are read too. The text of a box in the `<floats-group>` at
  the end of the file has the part "other": the file does not say where in
  the paper it stands.
- Europe PMC puts the back matter in the body with sec-type (ack,
  contrib-info, ref-list): handled.

## Tables, figures and references

- Tables and figures (also those inside a paragraph) go to
  tables_figures: the caption, then one row per table row (a table
  nested in a cell is read once, as that cell's text; rows and keywords
  get the same hyphen normalising as the text). Cells:
  [tables-and-values.md](tables-and-values.md).
- References: one row per reference.

## Statements in the front and back matter

- Statements kept in the front matter are read as back matter
  (`front_statements`):
  - every `<author-notes>` footnote (section: its title, else the name
    of its statement type, else its fn-type);
  - the `<funding-group>`, also inside a JATS 1.3 `<support-group>`
    (section "Funding": the funding statement and each award group's
    funder and award id, with spaces between them; a funder without an
    award id beside an `<open-access>` statement, with no funding
    statement, pays the fee: section "Open access");
  - a `<custom-meta>` whose value has at least two words (PLOS "Data
    Availability", "None declared."; flags such as "OPEN-ACCESS: TRUE"
    are left out);
  - `<notes>` in `<front>`.

  A custom-meta statement already given in the front notes is read
  once.
- Footnotes and notes without a title (or with an empty `<title/>`),
  in the front and the back, are read under the name of their fn-type
  or notes-type when it is a statement type (STATEMENT_TYPES:
  COI-statement and conflict -> "Competing interests",
  financial-disclosure, supported-by and funding-information ->
  "Funding", data-availability -> "Data availability", ...), not under
  "fn-group".
- A formula in TeX (`<tex-math>`, `tex_text`): only the formula, without
  the TeX preamble and marks ("I2 ≥ 50%"); not read beside the same
  formula in MathML.
- Powers of ten (`exponent`): a `<sup>`, or the second part of a MathML
  `<msup>`, after a text that ends in 10 (sentences `TEN`: not "110",
  "0.10", "CD10" or "IL-10") is written with "^" when it is a number of up
  to three digits, with or without a sign ("10^5", "10^-5"; any minus or
  dash before it becomes "-"), a decimal, a range ("10^3–4") or one with its error
  ("10^5.7 ± 0.1"), not "1st". A sign may be raised alone ("10<sup>-</sup>5"). A
  citation (`<xref>`) and a list of numbers ("3,4") are not exponents. In
  TeX the "^" after a 10 stays (`TEX_POWER`), all others are taken out.
  In the cells of tables, a `<sup>` that starts with a digit gets a "^" right after any other number too ("4^1",
  "0.36%^1,2"; `text_of` with `cell`), as in a PDF; not a link to the reference list, which has its brackets.
  Other raised and lowered text is written as it is ("m2", "CO2").
- A paper without an "Introduction" heading: as in the PDF reader
  (`pdf_front.mark_unheaded_introduction`).
- Not read: the address of an `<ext-link>` whose text is not the
  address, and the captions of `<supplementary-material>` (both were
  tried on the transparency development set and found nothing more).
  A funder's `<institution-id>` (a registry DOI before its name) is not
  text.

## Tests

Made-up papers only (`tests/test_xml.py`; no real paper is stored),
among them a Europe PMC style paper with its back matter inside the
body.
