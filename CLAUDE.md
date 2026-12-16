# MethodTrace: notes for Claude

Write all project files in plain English.

## What MethodTrace is
A rule-based tool for meta-research on how papers report their methods.
The first profile is for qualitative evidence syntheses that use
thematic synthesis (Thomas & Harden 2008). For each paper and item, the
tool says whether the item is reported and shows where (the evidence
sentences with context). Each item needs a measured error rate (recall
and precision against a reference standard made by hand), so that
totals over many papers can be corrected and the error reported.
Perfect accuracy for single papers is not needed. The tool writes a
paper x item table that others can analyse in their own way.

## Principles
- The tool draws a rough map; close reading stays with people. Each result
  comes with its evidence sentences as a starting point for that reading.
  Switch an item to automatic judgement only when its recall and precision
  reach the target; for other items, show the evidence sentences and let a
  person decide.
- Always output the evidence sentences (with context) next to each result,
  so a person can check it later.
- Deterministic. Do not use an LLM in the core. If the tool cannot decide,
  output `unassigned`.
- Keep method-specific words out of the code. Put them in YAML dictionaries.
  The design should work for other methods, not only qualitative research.
- Validate with thematic synthesis first. Until validation is done, say
  clearly that performance has not been measured.
- Keep the MIT license. Do not add AGPL or GPL parts (for example PyMuPDF,
  Poppler, or code from rtransparency).
- Do not commit paper PDFs, text copied from papers, or extraction results.
  Write our own test sentences.

## Decision: Python is the main version
- Why: we must repeat validation many times (batch runs, scoring, dictionary
  fixes); it must handle thousands of papers; results must be reproducible;
  and Python has better PDF text extraction.
- PDF extraction: pypdfium2 (Apache/BSD). GROBID (section detection)
  and spaCy (parsing for tool uses) were tried in December 2026 and made
  the results worse on the check sets than our own rules: neither is
  used (decision by the user).
- Distribution: installable with pipx (`pipx install .`), one command
  `methodtrace`. Do not require Docker.
- Matching runs in Python only (decision by the user, December 2026):
  the browser viewer reads the exported JSON and does not match, so
  dictionary regexes need not work in JavaScript any more. Patterns
  ignore case by default; set `case_sensitive: true` on an item when
  case matters.

## Decisions on scope (made by the user)
- The stages of the method are items of their own (dimension `stages`), not
  only labels on tool hits. Set with `stages_as_items: true` in the profile.
  A heading that names a stage ("Stage 1: line-by-line coding") also counts.
- Tools for the whole review are in scope, not only analysis tools. Reason: in
  meta-ethnographies, authors often report screening tools but not analysis
  tools. Tools are grouped by what they were used for, not by their name:
  all tools are in one dimension `tools`, and the `use` column says what each
  was used for (reference_management, screening, data_extraction,
  quality_appraisal, analysis, record_keeping, unspecified, or unassigned). Use words are in
  the profile (`tool_uses`). The nearest use word wins, counted in words:
  same clause > same sentence > sentences around it > section heading. A tie
  is `unassigned`, with the candidates in `use_candidates`. Sentences around
  it count only if they are in the same section (or part, if there are no
  sections): the first sentence of Methods does not look back into the
  Introduction. The same holds for stages.
- Vague tool reports (decision by the user): keep apart "the paper does not
  say" and "the tool cannot decide".
  - `unspecified` = the paper does not say. Generic words that name no step
    (manage, organise, store, support, facilitate, assist, aid, handle) are
    a use marked `generic: true` in the profile. If one is the nearest word,
    or no use word is found, the use is `unspecified`, unless the heading or
    nearby sentences name a step. A generic word followed within
    `generic_window` (2) words by a step ("to facilitate the synthesis",
    "to manage and analyse data") counts as that step. "References were
    managed" stays reference management.
  - If a generic word is nearest but a step is named further away in the
    same clause or sentence ("used to manage data and support thematic
    analysis"), the step counts (rule `after_generic`), but only if no other
    tool is named in the sentence. A tie between a generic word and one
    step counts as the step under the same condition ("managed using NVivo
    to aid analysis", rule `tie_with_generic`).
  - `unassigned` = the tool cannot decide (a tie between steps, or a step
    that may belong to another tool: "Data were managed in NVivo and
    screened in Rayyan" gives NVivo `unassigned`).
  - Column `use_basis`: stated (same sentence), context (heading or nearby
    sentences), unspecified, conflict. Tool rates can be counted strict
    (stated only) or lenient (stated + context).
  - Reference standard: tool items get a use_basis (stated / context);
    annotators do not guess; tools with no step go to item
    tool_use_unspecified. The Summary sheet shows strict and lenient counts.
- "spreadsheet" counts (item `Excel / Spreadsheet`, in `tools`).
- Only the Methods part counts. Citations in the background (Introduction etc.)
  are left out. Set with `include_parts: [methods, unknown]` in the profile.
  Exception (decision by the user, 0.1.0): checking by several people is
  also read in the authors' contributions (`dimension_sections`).

## Code overview
- Corpus scripts: sample_openalex.py, fetch_xml.py (Europe PMC),
  fetch_aws.py (PMC AWS bucket, all files of an article), media_text.py
  (figures by OCR, supplements; for checking only), order_frame.py
  (fixed random order per year), make_screening.py (with automatic
  exclusion rules that only exclude), make_fulltext_screening.py
  (full screening, or `--light`: the light full-text check of a whole
  frame, two questions, decision by the user; column
  material_sentences from hint `material`, pattern agreed with the
  user), make_split.py. Usage in README.md.
- `src/matcher.py`: searches a list of sentences and writes a CSV. One row per
  sentence and item; if an item matches twice in a sentence, the matches are
  joined with "; ". If the matches point to different stages (or uses), the
  row is `unassigned` with rule `multiple_matches:conflict`. Stage items come
  from the `stages` list in the profile. `assign_use` gives tools their use.
  `keep_parts` filters rows by part.
- `src/pdf_text.py`: reads the text layer of a PDF with pypdfium2 and splits it
  into sentences with page numbers.
  - Removes page numbers and lines that repeat on many pages (headers,
    footers), also when pdfium glues a footer to a word broken at a line end.
    "Many" is a little under half the pages (at least 3), so odd/even page
    headers are caught.
  - `BREAK` is written as the escape "\ufffe" in the source, so an editor
    cannot silently change the character.
  - Line-end hyphens: pdfium marks them with U+FFFE. Keep or drop the hyphen
    using the paper's own words (see `Vocabulary`), plus a few general English
    rules (capital or all-caps parts, prefixes like self-, suffixes like -based,
    an "-ly" adverb the paper uses + a word of 4+ letters: previously-validated).
  - A small number right after a period is a superscript citation and ends
    the sentence ("Dedoose.35 Synthesis of findings").
  - Each sentence has a `part` and a `section` (the latest heading, which may
    be a subsection). Parts: abstract, keywords, introduction, methods,
    results, discussion, back_matter, references, tables_figures, other, or
    unknown before the first heading that sets a part (see `section_part`):
    - Common heading names (`PARTS`) start their part, numbered or not.
    - Numbered headings ("2 | METHOD", "2.4 | Screening", "1. Method") count
      only if the numbers go up in order, so numbered lists are not headings.
      A new numbered top-level section with another name is "methods" if its
      title is methods-like (`METHODS_LIKE`), else "other". A numbered
      line ending with "?" is a list item. A numbered common heading
      ("3 | RESULTS") is taken even if a list before it pushed the count
      too far, and the count starts again from it.
    - In the introduction, keywords (or before any part), a methods-like subheading
      starts the methods part. This covers Methods headings with other names.
    - "References" starts the reference list only in the second half of the
      paper (a table column called "Reference" once cut a paper short).
    - After the reference list, "Table N" / "Figure N" start their own section.
    - Tables, figures and captions by layout (`src/pdf_layout.py`,
      decision by the user to support PDF fully): characters with their
      boxes from pdfium, matched to pdfium's own page text (so the text
      is the same as before when nothing is found). Running-text size =
      the largest size with >= 15% of characters in long lines.
      Captions ("Table N", "Figure N", "Fig. N" + ".", ":", "|", capital,
      "continued" or line end, at the start of a block; "Table 1 shows"
      is not one). Table = lines after a table caption in reading order
      until the running text resumes (two prose lines, a prose line that
      ends a sentence, "...:" + prose), a common heading of running-text
      size ("Results", "3 RESULTS"), a numbered heading with a dot or
      "|", a "Box N" line (boxes stay running text, as in XML) or the
      next caption. Figure =
      text inside drawings / pictures on a page with a figure caption
      (not text boxes: >= 3 prose lines or a "Box N" line; not page
      backgrounds). Blocks (cells): a gap > 1 height and > 2.5 x the
      line's smallest space, or > 3 heights (justified text is one
      block). Running headers are never taken. Rows: part
      tables_figures, section = caption's first line, so cited figures
      are kept as in XML. About 0.3 s per PDF (was 0.07).
    - Headings by font (pdf_layout `line_style`): each line's font
      (first and last letter, pdfium font name) and size; running-text
      style = most characters in long lines of running-text size.
      Used only if >= 2 lines named like a body part are in another
      style (`heading_style`). Then a running-text-style line is not
      a heading if it is a top-level numbered line that is not a part
      name (a list item) or a guessed heading of >= 6 words
      (`PLAIN_HEADING_WORDS`); shorter lines keep the old rules (some
      papers set subheadings in the running-text font). Two or three
      heading lines in the same style are joined (`join_heading_lines`:
      capitals, a first line ending with "of" etc., or a second line
      starting small; < 100 characters, so numbered_heading still
      accepts it; a part name as second line only after a first line
      that runs on: "... AND" / "SUMMARY"). "Summary" inside the body
      keeps the part. Part-heading style checked per paper
      (`part_heading_lines`): the style shared by headings of >= 3
      different parts on >= 2 pages; a part name in another style is a
      subsection (part unchanged) if a part-style heading comes before
      it and the same part's part-style heading after it. Fonts differ
      a lot between papers: a looser form lost Methods hits. In the
      abstract, or on page 1 before any part, a part name with the same
      part's part-style heading after it is a label of a structured
      abstract: part abstract (December 2026, proposed by the user; on
      the check sets no cell changed, 17 abstract rows left out of
      Methods).
    - The PDF's outline (bookmarks, `outline_titles`), when it has
      one: a line equal to an outline title (letters and digits), on
      that title's page if known, not numbered and not in the
      running-text style, is a heading even if the line before did
      not end a sentence (a heading stored between the lines of a
      paragraph: "Methods/design"). Its part follows the usual rules.
      December 2026, decision by the user: on the check sets 2 cells
      (pdf_e26 38 -> 39: a heading now found as in the XML, which
      gives the same use error; one unannotated paper now has its
      Methods), 34 rows, mostly headings no longer glued to
      sentences. About two thirds of the check-set PDFs have an
      outline. Numbered headings by DP / LIS, XY-cut reading order
      and tables from thin rules were measured first and fixed nothing
      on the check sets; the user then asked for them as opt-in
      features for later profiles (profile key `pdf_reading`,
      run.PDF_READING, checked by matcher.load_profile; off by
      default, one PR each).
    - Tables without a caption (`pdf_reading.captionless_tables`,
      pdf_layout `ruled_tables`, December 2026): from page 2, a
      page-wide rule (>= 30% of the page) with >= 3 lines below it
      that are mostly not prose (<= 30%), < 30% reference-like lines
      (`REFERENCE_LINE`), no "Box N" line, ending at a prose band or
      an empty band > 4 heights; its grid needs >= 2 columns and >= 2
      body rows and must not be two text columns (2 columns, median
      cell >= 40 characters). Label: a first line "Table N
      (continued)"; else "Table N (continued)" at the top of a page
      after a table on the page before (the header is carried over by
      continue_table); else "Table (no caption, page N)". Bundled
      hits unchanged on every check set; with it on, unann_pdf lost 3
      cells in one paper (table text that had leaked into Methods).
      Known false tables: a flow diagram drawn with rules, a BMC
      "Additional file" block.
    - Numbered headings for the whole paper
      (`pdf_reading.heading_numbers`, `numbered_chain`, December
      2026): candidates = numbered lines (`chain_candidate`: the
      numbered_heading tests without the order; a top-level number
      with only a space and a title that is not a common or
      methods-like name is weak: <= 8 words, no comma, cannot start a
      chain) before the reference list; a line whose number is its
      page and whose title comes back with other numbers is a running
      footer; a top-level running-text-style line is left out as
      before. Score: 1 per heading, +0.5 for a common or methods-like
      name, minus 0.4 per skipped heading (`chain_step`: 2.2 after
      2.1.4 skips none, 3.4.1 after 3.3 skips one; at most 2 per
      step), a chain not starting at 1 pays for the numbers before
      it. The chain needs >= 2 headings and one named heading, else
      the paper keeps the line-by-line rule (and its numbered lists
      of subsections). A line repeating a chosen heading on the same
      page is a heading too; a numbered common name off the chain is
      still taken. Bundled hits unchanged; with it on, no cell changed
      on the PDF check sets (2 unannotated papers with other rows).
      Tuning numbers.
    - Reading order by XY-cut (`pdf_reading.reading_order`,
      pdf_layout `xy_order`, December 2026): applied to the kept lines
      of each page (after floats are taken out). Top and bottom bands
      of <= 3 lines set apart by a gap of 0.5 x the median line size
      stay before / after the rest as pdfium put them (a heading at
      the top of a page is not a header). A region is cut down at its
      widest gap between columns (>= 0.5 x size, no line crossing;
      always preferred), else across at its widest row gap (>= 0.2 x
      size) next to a wide line (>= 60% of the region), else the
      widest; turned lines go last. With it on, against off: annotated
      PDF sets disagreements 39 / 27 -> 39 / 28 (one new FP from a
      page-1 licence block moving), unannotated 4 cells (2 lost: a
      reference list under both columns read before the end of the
      right column; page-1 BMJ sidebar), 2 gained. Known limits: a
      full-width block under two columns with the gutter running
      through it; sidebars. Tuning numbers.
    - Superscripts (`pdf_reading.superscripts`, pdf_layout
      `superscript_text`, December 2026): a digit whose loose box
      starts >= 0.25 x the line's median letter height above the
      letters' median bottom and is <= 0.85 x that height tall is
      written as a superscript digit (one character for one). Running
      text only (not floats). run.run gives the matcher the sentences
      with superscripts as plain digits (citations.PLAIN_DIGITS), so
      item patterns ("studies18" in Other cited criteria) and hits are
      as without it; values see the superscripts (Python's \d does not
      match them). pdf_text SUPERSCRIPT also takes superscript groups
      with a space between ("1).²⁴ ²⁵ The"). With it on: no cell
      changed on the PDF check sets; rows in 25 papers, mostly
      sentences split right after spaced superscript citations. Greek
      letters checked: κ, μ, χ right; TeX maths fonts without a
      Unicode map (TeX-matha, TeX_CM_Maths_Symbols, about 70
      characters in the check-set PDFs) give wrong characters.
    - Lists without full stops (`list_break`): a list item ("2.", a
      bullet) or a capitalised line after an item starts a new
      sentence if its first word would have fitted at the end of the
      line before (pdf_layout `line_room`: room = the right edge of
      lines starting near the same left edge, upper quartile, minus
      the line's end and one line height; lead = first word's width).
    - Characters are matched to pdfium's page text as UTF-16 units (a
      character outside the BMP is two), with a bounded look-ahead, so
      one odd character cannot shift the boxes of the rest of a page.
    - A table of contents line ("Figure 1 ......", "……") does not
      cite a figure (matcher `cited_floats`). A caption's own label
      ("Figure 2", "Figure A1") decides whether it is kept.
    - An abstract without an "Abstract" heading (`mark_unheaded_abstract`):
      on page 1, before any part, two or more different labels at the
      start of sentences ("Background.", "Methods:") make part abstract
      from the first label to at most 3 sentences after the last one
      (an introduction without a heading may follow), stopping at a
      heading, "Keywords" or the end of the page.
    - Table text inside the running text (`mark_table_text`): a sentence
      that starts like a table row (two numbers or "-" cells and a
      capital abbreviation in the first six words, no small-letter word
      in the first four; a dash right after the first word is a
      separator) or "Table N (continued)" + column headings goes to
      tables_figures, section "Table text (PDF)". Numbered headings are
      never moved; after a row read as a heading, the next sentences
      get back the section before it. Narrow on purpose; many table
      rows are still read as text.
- `src/xml_text.py`: reads JATS XML (PubMed Central and publishers) with the
  standard library only, and gives the same output as pdf_text (page is
  empty). Tags are matched without their namespace, so publisher files with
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
  to tables_figures: caption, then one row per table row. References: one
  row per reference. Europe PMC puts the back matter in the body with
  sec-type (ack, contrib-info, ref-list): handled. Tested with made-up
  papers (`tests/test_xml.py`) and one real file (Thomas & Harden 2008 from
  Europe PMC). XML now comes from Europe PMC (www.ebi.ac.uk) or the PMC
  AWS bucket, both reachable from the cloud environment.
- `src/run.py` (was run_pdf.py): one PDF or XML file (.xml, .nxml) -> hits CSV (and, with `--sentences`, all
  sentences). Only hits in `include_parts` are written; `--all-parts` keeps all.
- `src/batch.py`: many papers (files or folders) -> OUT/hits/*.csv,
  papers.csv (errors, Methods found, Methods words, all_parts), paper_items.csv
  (found yes/no with evidence sentences) and paper_item_table.csv
  (paper x item, 1/0; ITEM_strict for tool items; empty if the paper
  could not be read). The items and their `match` come from
  annotation/items.yaml (`--items`). Same id twice (a.pdf, a.xml) is
  refused, also when only the case differs; a file named twice is read
  once. An output folder with hits files of other papers is refused;
  --accuracy with --all-parts is refused. An error in one paper is
  written in papers.csv and the batch goes on (`--stop-on-error` to stop). The profile is read once
  (run.run takes a loaded profile).
  `--tables` (decision by the user, December 2026, for later profiles
  that read values from tables, e.g. I² in a meta-analysis or the
  protocol table of a target trial emulation) writes tables.csv: one
  row per cell (run.TABLE_COLUMNS: table label, page, row, col, spans,
  role header / body / note, column heading, row label, text, caption,
  file_sha256, tool_version). Nothing is judged or counted; matching
  and hits are unchanged (checked: every hits file identical on the
  818 check-set papers). `run.py --tables FILE` for one paper.
  read_paper / run / extract_sentences(_xml) take `tables=[]` to fill.
- Table cells (`src/table_grid.py`, standard library only):
  - XML (`xml_text.table_cells_xml`): the cells of each `<table>` in a
    `<table-wrap>`, colspan / rowspan expanded (a cell given once, at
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
    `pdf_reading.captionless_tables`, below).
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
  numbered citations "[27]" are masked; an interval level ("95% CI")
  is skipped; an interval right after the number (brackets, or after
  "," / ";" + "95% CI", which may cross a clause delimiter) gives
  lower / upper; "0% to 85%" is a range (value empty). `relation` = a
  comparison sign right before the number, or words before it given as
  the sign (`RELATION_WORDS`: "greater than" >, "at least" >=, "no more
  than" <=, "approximately" ~; December 2026, decision by the user);
  the relation's words do not count in `window`. Tables: from the cells (whatever
  table_text says), a body cell whose heading, row label (not for the
  first column) or own text has the name; sentence rows from table
  cells are marked `in_table` (xml_text, pdf_text float_rows; notes and
  captions are not) and skipped in the text. Which analysis a value
  belongs to is not guessed. In the export JSON (schema 2) and the
  viewer since December 2026. The rule book
  has a "Values taken out" section. Known limits: superscript citations
  without brackets ("statistic 32.") are taken as values (PDF: not with `pdf_reading.superscripts`); values only
  in figures (forest plots as pictures) are out of reach.
- `src/export_json.py` (`methodtrace export`): a batch output folder ->
  one JSON file (format `methodtrace-review`, `schema_version` 2: values
  from values.csv per paper, table / row / col on evidence; 1 had
  neither; layout in its docstring) and / or, with --html, the viewer with the data
  inside (`<script id="embedded-data" type="application/json">`, "</"
  escaped). Judgements are made again from the hits with judge.py, so
  they equal paper_item_table.csv; each points to its hit rows, and
  matching rows not counted for a suspected negation are listed apart
  (negated_evidence). spans = offsets of the `match` texts in the
  sentence. A change to the layout needs a new schema_version, and the
  viewer must refuse versions it does not know.
- `viewer/index.html`: the browser viewer (one static file, no
  libraries, MIT; packaged as methodtrace.viewer). By paper / by item,
  definitions, evidence with marks and context, tier, a person's check
  per paper and item (localStorage, exported as CSV). Text from the
  JSON is put in with textContent only (never innerHTML): it comes from
  papers. `tests/test_export.py` checks the JSON and the embedded page;
  look at the page in a browser after changing it.
- `src/rulebook.py` (`methodtrace rulebook`): profile + items.yaml ->
  a Markdown rule book for people (docs/rulebook.md for the bundled
  profile). Per item: label, reported_if / not_if, and what the tool
  counts (patterns split into top-level alternatives, unless / near /
  reference_pattern / unless_list, negation), with the comments of the
  profile as notes. Notes are found by the indentation path of the line
  below them (`profile_notes`): keep the profile's two-space layout and
  write a comment right above the entry, key or pattern it explains.
  tests/test_rulebook.py fails if docs/rulebook.md is not up to date:
  after changing the profile or items.yaml, run
  `python src/rulebook.py --out docs/rulebook.md`.
- `src/phrases.py` (`methodtrace phrase`): phrases as a simpler way to
  write patterns (decision by the user, December 2026: in the profile
  itself, not in a separate file). Keys: `phrases` (dimension entries,
  with or instead of `pattern`; stages, with exact_patterns; tool_uses /
  checking_stages, with patterns), `unless_phrases`, `near_phrases`.
  matcher.load_profile turns them into patterns (`expand_phrases`) and
  removes the phrase keys, so the matcher is unchanged; a profile
  without phrases is read exactly as before. Syntax: space = spaces or
  hyphens, `word*` any ending, `a/b` any one, `[word]` optional, `...`
  up to 5 words in the sentence (`...N`, only between two words that
  must be there), word edges at both ends.
  Rewriting an existing regex as phrases is a rule change: test it on
  the check sets like any other. The rule book shows phrases as written
  with their pattern.
- `src/paper.py` (`Paper`, December 2026 refactoring): the sentences
  of one paper for the matcher: texts (as matched; superscripts as
  plain digits), pages, sections, parts, headings, the sentence dicts
  of run.read_paper (records) and meta (paper_id, file, file_sha256).
  run.run makes one (`Paper.from_records`) and gives it to search() and
  citations.citation_rows(); matcher.hit_row takes page, part and
  CELL_FIELDS (table, row, col) from it, so a new per-sentence column
  needs only the reader and matcher.COLUMNS. search() still takes a
  plain list of sentences (tests, matcher.py as a script).
- `src/profile_options.py` (December 2026 refactoring): the profile
  options that change reading and matching, in one place: TABLE_TEXT,
  PDF_READING, and SCOPE_RULES (every scope_rules key with its
  default; lookback / lookahead_sentences required). Code reads scope
  rules with `scope_rule(profile, key)`, never with its own default.
  `check_options` (called by matcher.load_profile) refuses unknown
  table_text, pdf_reading keys or values, unknown scope_rules keys
  (a typo was silently ignored before) and bad
  bracket_isolates_negation_dimensions. A new option: add it here
  first. run.TABLE_TEXT / run.PDF_READING are the same tuples.
- `src/paths.py`: where the bundled profiles and items.yaml are (the
  repository or the installed package); standard library only, so any
  module can import it.
- `src/judge.py`: hits -> found for each item: at least one matching
  row not marked negation_suspected; tool items lenient and strict
  (use_basis stated). annotation/compare.py imports it, so the table and
  the measured error use one rule. Only active items with a `match`. A
  `match` may name `parts` (decision by the user, December 2026): only
  rows from those parts count (planned in methods vs done in results);
  judged_items refuses names outside PART_NAMES; the rows must be in
  the hits (include_parts, or --all-parts). The rule book shows them.
- `src/make_map.py`: paper_item_table.csv -> rates.csv (raw + Wilson CI;
  tier from compare.py results on an evaluation sample; Rogan-Gladen
  corrected rate with Monte Carlo CI for tiers auto / map, Jeffreys beta
  draws, seed per item and group), rates by `--by` columns (of
  `--papers` or of the table), cooccurrence.csv and cooccurrence.svg
  (heat map, own SVG, no plotting library). Tier cut-offs are constants
  at the top (user decisions). Tool items lenient by default (decision
  by the user). Co-occurrence corrected for pairs of auto / map items
  (decision by the user): the 2x2 table is inverted through each item's
  error matrix, assuming errors independent given the true values;
  share of both kept within its Frechet bounds, margins = the corrected
  rates; Monte Carlo CI (Dirichlet for the table, Jeffreys beta for
  Se / Sp; draws with phi undefined counted in the note);
  cooccurrence_corrected.svg. `--reference` (compare.py
  --reference-table): papers with a reference value counted by it, the
  others corrected (`combined`); their share is drawn from its Jeffreys
  beta in the intervals (superpopulation, decision by the user).
  differences.csv: group minus first
  group with shared Se / Sp draws. A warning if the accuracy file has
  fewer than 80 papers (MIN_SAMPLE). cooccurrence_phi(_corrected).svg: phi on
  a diverging scale (BLUE_ARM / RED_ARM, grey midpoint). --cooccurrence-by
  (cooccurrence_by.csv); methods_length added from methods_words.
  `compare.py --pair-errors` checks the independence on a reference
  standard, within the four groups of reference values (A yes / no x
  B yes / no), since the assumption is independence given the true
  values.
- What was synthesised (decision by the user, December 2026): dimension
  `synthesised_data` in the profile, three yes/no items in items.yaml
  that encode the agreed five categories (all findings text; quotes
  only; interpretations only; both; not stated). Annotated from the
  2021-2025 sample on.
- Packaging (pipx / pip): pyproject.toml maps src/ to the package
  `methodtrace`, config/profiles/ to methodtrace.profiles and
  annotation/ to methodtrace.annotation (items.yaml as data). Modules
  import relatively when `__package__` is set, plainly as scripts, so
  both ways keep working; `tests/test_cli.py` imports every module as a
  package. `src/cli.py` is the `methodtrace` command (run, batch, map,
  export, rulebook, phrase, profiles; workbook, upgrade-workbook, compare need openpyxl, extra
  `annotation`). A new module must follow the same import pattern.
- Long reader and matcher functions are split into named steps
  (December 2026 refactoring): xml_text `XmlReader` (one method per
  part of the article; extract_sentences_xml makes one and calls
  read), pdf_text extract_sentences (flat_lines, heading_chain,
  numbered_line, starts_section, part_after_heading), matcher search
  (stage_rows, dimension_rows, merged_row) and assign_use
  (use_in_sentence, then use_from_context).
- `src/citations.py` uses only public matcher functions (December
  2026 refactoring): `excluded` (unless / unless_list), `near_ok`,
  `match_fields` (clause, stage and negation of a match at a position,
  the same for matches by name in search()) and `hit_row`. A change to
  how a match is judged goes in match_fields, so both kinds of rows
  follow it.
- `src/citations.py`: citations found through the reference list
  (decision by the user: numbered references are supported too, so that
  citations are found in every style; author-year citations are mostly
  found by the name patterns, e.g. "Thomas and Harden, 2008").
  Numbered (Vancouver) papers: rebuilds the numbered reference list
  (numbers 1, 2, 3 ... in order; the next number may be glued to the end
  of the entry before it in a PDF), finds the entry that matches a
  citation item's `reference_pattern`, and adds a row (rule
  `numbered_reference:N`) for each sentence that cites N as "[N]" or as a
  superscript glued to the text ("synthesis,30") or after "ref." /
  "refs." ("based on refs. 12–14"). Not decimals ("0.82"),
  not page numbers ("p75"). In XML without reference labels, references
  are numbered by their place in the list when the in-text citations are
  numbers. Author-year (APA, Harvard) papers in XML (v0.39): the
  citation's `<xref rid>` points to the `<ref id>`; if that entry matches
  `reference_pattern`, a row is added (rule `xml_reference:ID`), which
  finds citations written differently from the name pattern. xml_text
  marks each citation's place while building the text (private-use
  characters, removed after), so it goes to the sentence it stands in. Author-year
  PDFs: only the name patterns.
- Checking by several people and q markers (0.1.0; decision by the user
  to promote these drafts): dimension `checking` (Independent, Checked,
  Discussed, Third person, Agreement statistic) and `q_markers` (Themes
  emerged, Inductive, Going beyond, Reflexivity). A checking hit gets its stage (selection / analysis) as
  its `use`, from its own word list (`use_vocabularies: {checking:
  checking_stages}`), with the heading before the sentences around it
  (`use_heading_first`). `named` (other items in the sentence) is now
  per dimension, so checking hits do not change tool uses; the "other
  tool in the sentence" rule (other_tools) applies to tool_uses only. Items
  matched by item and use are judged once (no strict column).
  Authors' contributions are read for checking only (decision by the
  user): profile `dimension_sections: {checking: <section title
  pattern>}` keeps a dimension's hits in those sections whatever the
  part (keep_parts / kept_indices); xml_text reads `<fn fn-type="con">`
  (front or back, in any fn-group, text in paragraphs or not) as
  back_matter section "Author contributions", and a `<notes>` / `<app>`
  with its own title as a section of that title.
  Other checking / q items stay draft. check_analysis_checked and
  q_reflexivity have `person_decides: true` in items.yaml (decision by
  the user): make_map puts them in tier person whatever their accuracy.
- An item listed twice in a dimension (same name, other conditions or
  negation rule): the matches of all its entries make one row per
  sentence; `ignore_negation` is per entry. Citation numbers: only
  tool names (dimensions whose word list is tool_uses) are masked first.
- A heading that names two stages is skipped when `use_heading_first`;
  if nothing else decides, the use is `unassigned` (conflict).
- Negation (`negated`): a negation word in the clause, near the match
  (`negation_window`); it does not reach past `negation_breaks` (", and",
  ", but", ", so", " and ") when both sides are clauses
  (`negation_break_clause`), so "not searched, and EndNote was used"
  keeps EndNote. Separate from clause_delimiters, so uses do not change
  (sixth review). " and " without a comma changed no cell on the check
  sets; kept by the user.
  A match inside round or square brackets is negated only by a word
  inside them (citations: "no new codes were derived (Braun & Clarke,
  2006)"). A match that is itself a whole bracket counts as inside it:
  numbered citations "[29]" and XML citations "(Braun et al., 2006)"
  (decision by the user, December 2026, seventh review; "We did not use
  [3]" is then not negated either; glued superscripts "derived,2" still
  are). On the check sets: 19 rows lost the negation flag, 2 unannotated
  cells 0 -> 1, no annotated cell changed. `scope_rules.bracket_isolates_negation: false` lets the
  clause around the brackets reach in, for profiles that name a measure
  in brackets after a negated sentence ("Heterogeneity was not assessed
  (I2)"; proposed by the user for a meta-analysis profile). The bundled
  profile keeps true: false wrongly negated 8 citation rows on the check
  sets (3 cells). Per dimension (decision by the user, December 2026):
  `scope_rules.bracket_isolates_negation_dimensions: {dimension: bool}`
  overrides it for those dimensions ("stages" for stage items);
  matcher.load_profile refuses unknown dimensions; negated() takes
  the dimension (matcher, citations).
- Clause delimiters inside brackets (`scope_rules.bracket_keeps_clause`,
  P08, decision by the user, December 2026): true = a delimiter inside
  round or square brackets opened before it does not split
  (matcher.bracketed / clauses, citations, values.clause_end). For
  statistics in brackets in later profiles. The bundled profile has
  false: true changed no annotated cell and one unannotated tool use
  for the worse (PMC5461419 Excel data_extraction ->
  reference_management).
- Steps of different people (decision by the user): `scope_rules.agent_breaks`
  (agent phrases such as "by one reviewer") between two step cues stops
  them being joined.
- One tool, several steps (decision by the user): if a tool's clause names
  several steps and no other tool is in the sentence, use is all of them
  joined with "|" (rule `same_clause:all_uses`), e.g. Covidence
  "reference_management|screening".
- Figures cited from the Methods (decision by the user: in scope for the
  reference standard). The tool keeps hits in figures cited by kept
  sentences (`include_cited_floats: [figure]`); tables are not kept,
  because tables cited from Methods often list the included studies.
- `evaluation/` (not packaged): run_sets.py (batch + compare.py on the
  sets of a YAML file; summary.csv, run_info.json; a used run folder is
  replaced only with --overwrite and only if it has run_info.json),
  diff_runs.py (changed cells with FP / FN before and after; --rows),
  pdf_vs_xml.py, tables_vs_xml.py (PDF table cells against the XML
  cells of the same papers, from two tables.csv). The sets file with real paths stays outside the
  repository. This is how rule changes are checked (see Tests).
- `examples/`: four made-up papers (XML, written for the example; the
  only XML files not ignored by .gitignore), made-up reference values
  (`reference.yaml`), `fill_workbook.py` (fills a workbook with them)
  and a walk-through (`examples/README.md`). `tests/test_examples.py`
  runs it and checks the expected hits and the example_d misses; a rule
  change that alters these needs the test and README updated.
- `config/profiles/thematic_synthesis.yaml`: dictionary for thematic synthesis
  (changes in CHANGELOG.md)
- `tests/`: about 300 test sentences (`python tests/test_matcher.py`), a PDF test,
  a table test (test_tables.py, made-up tables), a values test
  (test_values.py),
  an XML test, a citation test, annotation, corpus and consistency tests;
  run them all with `python tests/run_all.py`. The test PDF is made at run time by
  `tests/make_pdf.py`, so no PDF is stored in the repository.
- Known PDF reading issues: "re-engagement" and "navigator-provider" lose their
  hyphen; title, authors and affiliations on page 1 are mixed together;
  inline headings ("Theme 1: ... The first theme") are not split off; an
  abstract with "Methods" on its own line counts as the Methods part
  unless the paper's part-heading style is found (see above).
  Papers whose Methods heading has an unusual name ("Review approach") stay in
  the part before it, so their hits are dropped, unless the PDF's
  outline names the heading. Check with `--all-parts`.
- Known dictionary issue: "free codes were grouped into descriptive themes"
  gives stage 1 and stage 2 rows, and tool hits in it are `unassigned`.
- Known use errors: "exported to EndNote, and duplicates were removed and
  then imported into Covidence" gives Covidence `reference_management`
  (it was the screening tool; the section heading says Screening). "The
  spreadsheet will also include categories relevant to data synthesis" gives
  `analysis` (it was the extraction spreadsheet).
- If a numbered heading is missed, later numbered sections are missed too
  (the order breaks). They stay in the part before them.
- Patterns are compiled once (`rx` is cached), for batch runs.
- Not done yet in the tool: supplements and OCR (only corpus/media_text.py,
  for checking); PDF tables without a caption and without rules, and
  captionless tables when `pdf_reading.captionless_tables` is off
  (neither taken out of the text nor in tables.csv).
- "found" in the batch output is what the tool found. Which items may be
  counted as reported without a person's check depends on each item's
  measured error: batch.py --accuracy (compare.py results) writes
  item_tiers.csv (tier, Se, Sp, PPV) and a tier column in
  paper_items.csv (decision by the user); without it the tier is
  not_measured, or person for person_decides items. A given accuracy
  file without result rows is refused (`compare.py --results` writes
  one). make_map writes the
  same item_tiers.csv and PPV next to Se / Sp (decision by the user).

## Versions
- The code version is in `src/version.py` (one place). The profile,
  `annotation/items.yaml` and `corpus/screening.yaml` carry their own
  `version`. Every output row has `tool_version` and `profile_version`.
- List changes in CHANGELOG.md.
- Between releases (decision by the user, December 2026): the code and
  any YAML file whose rules changed carry a development version of the
  next release ("0.2.0.dev0"), so output made from main is not taken
  for the last release; CITATION.cff keeps the last release
  (tests/test_consistency.py allows this). A file that changed only in
  comments keeps its version.
- A release: set the new version in `src/version.py` and in
  `CITATION.cff` (`version`, `date-released`; tests/test_consistency.py
  checks they match), move "Unreleased" in CHANGELOG.md to the version,
  merge, then make a GitHub release with tag vX.Y.Z. Zenodo archives
  each release and gives it a DOI (the concept DOI covers all
  versions); add the DOI to CITATION.cff and the README once known.

## Tests
- Run all with `python tests/run_all.py` (Python 3.9-3.13). GitHub
  Actions (.github/workflows/tests.yml) runs them on every push to main
  and every pull request: Python 3.9-3.13, the lock versions, the lowest
  versions of requirements.txt, and the installed command on Linux,
  macOS and Windows. Keep requirements.txt lower bounds and the
  "lowest versions" job in step. Test
  sentences are made up; the test PDF and XML are made at run time.
- A change to the rules is checked on the annotated papers and on
  unannotated papers (new false hits, lost hits) before it is kept,
  with evaluation/run_sets.py and diff_runs.py;
  changes are proposed and tested one at a time.
