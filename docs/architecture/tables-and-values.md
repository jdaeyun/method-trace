# Tables and values

Table cells (both readers), matching in tables, and numbers taken out
of the text and tables.

- Table cells (`src/table_grid.py`, standard library only):
  - XML (`xml_text.table_cells_xml`): the cells of each `<table>` in a
    `<table-wrap>`, colspan / rowspan expanded (colspan at most 1000,
    as in HTML; rowspan at most the rows left; a cell given once, at
    its first row and column; a row-spanning first-column cell is the
    label of every row it spans); header = rows in `<thead>`, or rows
    of `<th>` only when there is no `<thead>`. `label_cells` adds the
    column heading (header cells over the column, top to bottom,
    " / ") and the row label (first column), for XML and PDF alike.
  - PDF (`pdf_layout.table_cells` -> `table_grid.build`): pdfium gives a
    table's text in its own order (often cell by cell down a row), so
    the grid is rebuilt from positions. Pieces = blocks of each table
    line (`Line.fragments(TABLE_GAP, table=True)`: a gap > 0.6 height
    splits, without the justified-text test, and a jump back to the left
    starts a new piece). A table whose lines are turned (landscape page;
    `Line.angle` from pdfium, clockwise) is turned first, with its
    rules; lines turned another way (a page footer) are dropped. Rules =
    thin long paths, segments at one height joined. Notes = last lines
    across >= 60% of the table and >= 2 columns. Columns = x runs
    covered by at most max(1, 2%) of the pieces, >= 0.5 height wide.
    Rows: vertical extents joined where they overlap by > 0.3 height;
    a gap is a row break if gaps are of two kinds (> 2 x the usual and
    > usual + 0.25 height), if a rule lies in it, or always when all
    gaps are alike; then a row is split per line when its columns have
    the same lines or >= 70% of its lines have a first-column piece and
    another piece, else at each block of first-column lines when there
    are two or more. Header = rows above the first rule across >= 70%
    of the table with pieces in >= 2 columns above it, else the first
    row. A later part ("Table 2 (continued)") without its own header
    gets the first part's header if the column count matches
    (`continue_table`). Measured on the 44 PDF / XML pairs
    (evaluation/tables_vs_xml.py): 127 of 130 tables; XML body cells
    with the same text 75%, also same heading and row label 61%,
    inside a larger PDF cell 13% (tuning numbers, December 2026).
    Known limits: tables as pictures; narrow column gaps that pieces
    cross; long wrapped cells with no spacing and a first column that
    also wraps; a header of several lines without a rule (only the
    first row); tables without a caption on their page (unless
    `pdf_reading.captionless_tables`, in pdf.md).
  - Matching in tables (decision by the user, December 2026): the
    profile key `table_text` (run.TABLE_TEXT; matcher.load_profile
    refuses other values) is `rows` (default: XML one sentence per
    `<tr>`, cells joined with " | "; PDF the table's lines as pdfium
    gives them) or `cells` (`table_grid.cell_units`, used by
    xml_text and pdf_text float_rows: each header row as one text,
    each body cell as "row label | column heading: text", a
    first-column cell only when the rest of its row is empty, each
    note; a PDF table without cells keeps its lines). For profiles
    that read an item and its value from different cells (I² in a
    results table, the protocol table of a target trial emulation).
    The bundled profile keeps `rows` and does not count tables anyway:
    every hits file identical on the check sets. With cells, the
    (paper, table, item) sets of PDF and XML agree better on pdf_e26
    / e26 (`--all-parts`; private notes). Hits have the columns
    `table`, `row`, `col` (matcher.COLUMNS; December 2026, decision by
    the user): table label, and row / column of a cell (cells), the
    row of an XML table (rows), the table only (PDF lines); empty for
    text. The readers put them on the sentence dicts; matcher.hit_row
    takes them from the Paper (paper.CELL_FIELDS). An XML table
    without a label is named "Table (no label: SECTION)", from the
    second in a paper "Table (no label 2: SECTION)" (xml_text
    `table_name`; decision by the user, December 2026), in hits,
    tables.csv and values.csv; the section column stays the section. Bundled hits
    identical apart from the new columns.
- Values (`src/values.py`, decision by the user, December 2026; design
  agreed in the private notes): the tool takes numbers out and does no
  statistics. Profile key `values`: entries with name, pattern (or
  phrases, expanded by phrases.expand_phrases), parts (default all but
  references), window (4 words), decimal_comma (false);
  matcher.load_profile checks them (`check_values`). batch writes
  values.csv (VALUE_COLUMNS) when the profile has values; run.run
  takes `values=[]` (and then reads tables too); run.py --values.
  Rules agreed with the user: the first number after the name in the
  same clause (clause_delimiters), at most `window` words between;
  numbers before the name are not taken; other name matches and
  numbered citations "[27]" are masked (but not two whole numbers in
  square brackets right after a value that lies between them: "75%
  [60-85]" is an interval, "0.8 [3, 4]" a citation); an interval level
  ("95% CI", "95 % Confidence"; any case) is skipped; an interval right
  after the number (brackets, or after "," / ";" + a level such as "95%
  CI", "95.0% PI", which may cross a clause delimiter; labels in any
  case) gives lower / upper; "0% to 85%", "0%–85%" and "0%-85%" (a
  hyphen with no space on either side) are ranges (value empty). `relation` = a
  comparison sign right before the number, or words before it given as
  the sign (`RELATION_WORDS`: "greater than" >, "at least" >=, "no more
  than" <=, "approximately" ~; December 2026, decision by the user);
  the relation's words do not count in `window`. Between the sign (or
  words) and the number may stand any spaces and numbered citations
  ("I2 >=   50%", "I2 < [12] 50%"; December 2026, code review: the sign
  was looked for in the 4 characters before the number only). An "=" is not read as the sign when it is the second half of
  "<=" or ">=" and the search window starts between the two
  characters (code review 9). Tables: from the cells (whatever
  table_text says), a body cell whose heading, row label (not for the
  first column) or own text has the name (a numbered citation in the
  cell, "[12] 75", is not its value, as in the text; December 2026,
  code review); sentence rows from table
  cells are marked `in_table` (xml_text, pdf_text float_rows; notes and
  captions are not) and skipped in the text. Which analysis a value
  belongs to is not guessed. In the export JSON (schema 2) and the
  viewer since December 2026. The rule book
  has a "Values taken out" section. Known limits: superscript citations
  without brackets ("statistic 32.") are taken as values (PDF: not with `pdf_reading.superscripts`); values only
  in figures (forest plots as pictures) are out of reach.
