# Commands and outputs

One paper, a batch, the judgement per item, the map with corrected
rates, the export for the viewer and the rule book. The formulas of the
rates, corrections and intervals, with their assumptions, are in
[docs/statistics.md](../statistics.md).

The CSV files hold the text of papers as written. A spreadsheet may
read a cell that starts with "=", "+", "-" or "@" as a formula: import
them as text, or open them only from papers you trust. The workbooks
the corpus scripts write store such text as text, not as a formula.

## Title, DOI, year and journal; papers that are there twice
- papers.csv of batch and of parse ends with title, doi, year and journal (`about.ABOUT`) and
  same_as. The JSON of parse has the first four as "about". The readers give them with the
  text checks (`quality["about"]`).
- For XML they come from the article's metadata (`xml_text.about_xml`). The year is the earliest
  of the publication dates, without those of PubMed Central, manuscripts, preprints and
  updates (`OTHER_DATES`).
- For a PDF only the DOI (`about.about_pdf`): that of the file's description, else that of page 1
  or, if it has none, page 2: the only DOI there, or the only one of several that is also on
  another of the first four pages. Else none: a wrong DOI would join two papers.
  A DOI broken at a hyphen at a line end keeps the hyphen (`dois`).
- `about.mark_same` fills same_as when all papers are read: the first paper with the same
  file_sha256 or DOI. `same_note` is what batch, parse, sampling.py and make_map.py tell (the
  last two from the papers.csv of the run). Nothing is left out for it.

## One paper and a batch

- `src/run.py`: one PDF or XML file (.xml, .nxml) -> hits CSV (and, with `--sentences`, all
  sentences). Only hits in `include_parts` are written; `--all-parts` keeps all.
- `src/batch.py`: many papers (files or folders); `_Reader.read` reads
  and judges one paper, `batch` writes. With `--jobs N` the reading is
  done by N processes (`in_parallel`; started with "spawn" on every
  system, each reads the profile itself), and the results are written by
  the main process in the order of the papers, so the files are the same
  as with one. Output: OUT/hits/*.csv,
  papers.csv (errors, Methods found, Methods words, all_parts, versions,
  items_file: the items file used, by bundled name or by the path given,
  `paths.items_label`; and title, doi, year, journal and same_as: the section above), paper_items.csv
  (found yes/no with evidence sentences) and paper_item_table.csv
  (paper x item, 1/0; ITEM_strict for tool items; empty if the paper
  could not be read). The items and their `match` come from
  the items file: `--items` (a YAML file or a bundled name, e.g.
  items_tte), else the one the profile names (key `items`), else
  annotation/items_transparency.yaml, the default profile's (`run.choose_items`). An items file whose active
  matches name dimensions, items or uses the profile does not have is
  refused (`judge.match_problems`), so a profile is not run with another
  method's items by mistake. Same id twice (a.pdf, a.xml) is
  refused, also when only the case differs; a file named twice is read
  once. An output folder with hits files of other papers is refused;
  --accuracy with --all-parts is refused. An error in one paper is
  written in papers.csv and the batch goes on (`--stop-on-error` to stop). An error in
  reading a table alone does not lose the paper: it is read, with reading = note and
  "an error of the tool in reading tables (TypeError on page 4)", also an XML file
  (without the page) and whether the profile uses tables or not. The profile is read once
  (run.run takes a loaded profile).
  `--supplements FOLDER` (an
  item reported only in a supplement is reported = no, and supplement
  hits stay out of the judgement, shown to a person as a flag):
  src/supplements.py reads FOLDER/PAPER_ID/ (the folder name may differ
  in case; fetch_aws.py's article files PAPER_ID.N.xml/.pdf/.txt/.json
  and a file with the paper's own name are left out). One Paper per file
  (context stays in the file), all sentences searched, part
  "supplement", the file name in the hits column `file`, each file's
  own file_sha256. paper_items.csv gets in_supplement (judge on the
  supplement hits, with the items' match `parts` dropped: a supplement
  has no parts) and supplement_evidence; supplement_hits/PAPER_ID.csv;
  papers.csv supplement_files / supplement_sentences /
  supplement_not_read. found and paper_item_table.csv are not changed,
  except for items with `supplements: true` (judge.counts_supplements;
  PRISMA and ENTREQ, the CERQual levels and tables): their supplement hits
  with supplement_cue "yes" (judge.supplement_rows) count as found and
  are in the evidence. supplements.mark_cues sets supplement_cue from
  the profile entry's `supplement_pattern` (of each entry with the
  row's name) (a sentence-level pattern:
  checklist title, printed source line, figure caption at the start of
  the sentence); supplement_hits/ has the column (SUPPLEMENT_COLUMNS).
  On the PMC papers with media, the pattern keeps the 10 PRISMA
  checklists / diagrams and drops a pointer to the paper's own figure;
  for ENTREQ (also `supplements: true`) it keeps the 7 checklists and
  drops a protocol's plan and a reference line. export_json does the same
  (it reads supplement_hits/ and adds the rows that can count, part
  "supplement", the file name in section; JSON schema unchanged), and
  so does annotation/compare.py with --supplement-hits: one rule,
  judge.found_with_supplements (judge.supplement_item: the item without
  match parts).
  Readers: docx/pptx and xlsx (part names in any case) from the XML in the zip (standard
  library; of a word in a workbook not its reading in kana, `rPh`; a part that unpacks to more than 200 MB is not read, so a zip
  bomb is "not read", not a full memory; in docx / pptx a tab or line break is a space, a no-break hyphen "-", and a text
  box is a paragraph of its own, read once: not inside its anchor
  paragraph and not again from mc:Fallback), PDF through pdf_text.extract_sentences (parts set to
  "supplement"), .txt (UTF-8, or UTF-16 with its byte-order mark), old Office formats through LibreOffice when it
  is installed (a separate process with its own user profile, so
  conversions can run at the same time, given the file's full path;
  otherwise "not read"); a paper's supplement folder is found from one
  listing of the folder (kept while the folder is unchanged); images are
  not read (OCR on hold); peer
  review files are left out. corpus/media_text.py uses the same readers
  and adds OCR. On the PMC check papers every item a person had found
  only in a supplement was flagged, but most flags were checklist
  wording, tables of the included studies or search strategies.
  Notes on the reading (doubtful PDFs are read
  as usual and marked, not left out): papers.csv gets the columns of
  src/pdf_quality.py (`reading` ok / note, `reading_notes` and the numbers)
  for each PDF, empty for XML (the text checks are made on the PDF
  already open for the sentences, pdf_doc.py); reading_notes.csv lists the papers with
  `reading` = note (and files that could not be read). It is a record, not a
  list of papers to correct: values corrected for these papers alone
  would break the correction with a random judged sample (statistics.md). The tables of each
  PDF are always collected for the check (it costs almost nothing);
  "tables not rebuilt" is a reason only when the profile reads table
  cells (`table_text: cells`) or values are asked for, because on the
  check sets 23 of 194 PDFs have such tables (mostly "continued"
  parts) that do not matter to the thematic-synthesis profile. On the
  194 check-set PDFs no PDF has a note (largest odd share 0.9%,
  unmapped 0.3%, picture pages 4%, fewest characters a page 2139);
  the limits (2%, 2%, half the pages, 300 a page) were set above that
  spread and on made-up PDFs. A picture page is one with almost no
  text whose pictures cover over half of it together (a scan stored
  as strips counts). Two reasons from the words (PDFs of 500 words
  or more; columns reading_english_words, reading_shifted_words):
  "not in English?" when under 5% of the words are common English
  words (the, of, and, ...; an English paper has about a fifth), and
  "garbled text (letters shifted)" when the words that are a common
  word with each letter moved 3 on ("wkh", "ri") are 10% or more of
  the common words (a font whose codes are off: no odd character, no
  Unicode error). The profiles' rules are written for English papers.
  No check-set PDF has either reason. reading_lost_letters looks at the
  lines as they were read, after repairs, for a font that gives joined
  letters as another sign or as none: "(is", ",e" for "This", "The"
  (`TH_WORDS`), and "signi cant", "di!erent" for words with fi, ff, fl or
  ffi (`LIGATURE_WORDS`). It is the share of these words that lost their
  letters, the larger of the two kinds; a kind with fewer than five
  words that lost theirs (`MIN_LOST_WORDS`) counts as 0. Over 0.2 (`MAX_LOST_LETTERS`) the reason is "garbled
  text (letters lost ...)", if the paper is in English. The characters of
  such a text are ordinary ones, so no other check sees them.
  reading_lost_signs counts the
  characters without a usable Unicode value right before a number: a
  minus, plus-minus or "at least" sign from a font that does not say
  which sign it is, so that "-0.67" is read as "0.67" (signs read from
  their glyph names or by their shape, `src/pdf_signs.py` and
  `src/pdf_shapes.py`, do not count). Five or more
  (`MIN_LOST_SIGNS`) are a reason ("signs not read"), under the same
  condition as "tables not rebuilt": only when table cells or values
  are used. A sign read as another character is not seen.
  reading_tables_doubtful counts the tables with a `table_check` in
  tables.csv and values.csv (`table_grid.table_doubts`; for each part of
  a table; empty for XML): no grid (fewer than two rows or columns);
  a space one letter height wide inside a cell (`CELL_GAP`) in 2% of the
  body cells; three or more rows with one cell that are half of the
  rows; a row label of six lines (`LABEL_LINES`) in 2% of the body
  cells; more than half of the columns without a heading, in a table of
  four columns or more with a header (`DOUBT_COLUMNS`); two or more
  header rows that are half of the rows; two or more texts that go on in
  the row below, in 5% of the body cells (`texts_going_on`: a text of more
  than 12 characters without an end over one that starts with a small letter
  or a closing sign, not in a column where most texts start with a small
  letter, such as a list of terms); two texts in one place, one of them over
  several columns or rows, above the last row without such texts
  (`two_in_one_place`; below it they are mostly notes); one row of body cells or none, while
  rules with the ends of the table's rules lie below it, before the next
  caption: the first one more than `CUT_GAP` (5) text heights away with lines
  between, or lines in two of the spaces between them, as in a table with a rule after
  each row (`pdf_tables.rules_go_on`). reading_tagged
  (yes / no) says whether the PDF calls itself tagged; it is no reason.
  Half of a
  paper's tables, two or more, are a reason ("doubtful tables"), under
  the same condition as "tables not rebuilt". Each sign was tried on its
  own: tables with it were wrong (against the XML) several times as
  often as others. Tried and left out: columns without a heading or with
  the same heading, rows without a label, long headings, two numbers in
  one cell (right too often).
  table_level in tables.csv and values.csv (`table_grid.table_level`; for
  each part of a table; empty for XML) is "doubtful" for a table with a
  `table_check`; "clear" for one with a plain layout: one or two header rows
  (`CLEAR_HEADER`), no result among the headings (`RESULT`: a value with a
  decimal, or a number with another one in brackets or after a plus-minus
  sign), a heading and a row label for each value (`is_value`) outside the
  first column, and a text in 80% (`CLEAR_FILLED`) of the places of the body
  rows that have more than a label; "ordinary" for the rest. The idea: tables
  that are read rightly are alike, those read wrongly are wrong in many ways,
  so it is easier to say which tables are plain than which are wrong. The share of
  wrong tables rises from clear to ordinary to doubtful, for tables of numbers and of
  text, also on papers that the rule was not made with. Tried and
  left out as conditions (hardly fewer wrong tables, many fewer clear ones): the
  table lies on one page, no nearly empty column, one kind of values in each
  column, no heading twice. Tried and left out for finding more wrong
  tables: a weighted score of 15 signs (no better than `table_check`), and
  reading each table again with other limits and marking those that change
  (most of them were right, and it takes several times as long).
  `--tables` (for later profiles
  that read values from tables, e.g. I² in a meta-analysis or the
  protocol table of a target trial emulation) writes tables.csv: one
  row per cell (run.TABLE_COLUMNS: table label, page, row, col, spans,
  role header / body / note, column heading, row group, row label, text, caption,
  file_sha256, tool_version, table_check, table_level, and left, top, right, bottom: the
  box of the whole table on its page, empty for XML). Nothing is judged or counted; matching
  and hits are unchanged (checked: every hits file identical on the
  818 check-set papers). `run.py --tables FILE` for one paper.
  batch writes tables.csv and values.csv paper by paper (flushed after
  each), so a long run does not hold every cell in memory and the rows
  of the papers read so far stay if it stops.
  read_paper / run / extract_sentences(_xml) take `tables=[]` to fill.
## Judging

- `src/judge.py`: hits -> found for each item: at least one matching
  row not marked negation_suspected; tool items lenient and strict
  (use_basis stated). annotation/compare.py imports it, so the table and
  the measured error use one rule. Only active items with a `match`. A
  `match` may name `parts`: only
  rows from those parts count (planned in methods vs done in results);
  judged_items refuses names outside PART_NAMES; the rows must be in
  the hits (include_parts, or --all-parts). The rule book shows them.
- "found" in the batch output is what the tool found. Which items may be
  counted as reported without a person's check depends on each item's
  measured error: batch.py --accuracy (compare.py results) writes Se,
  Sp, PPV with Wilson intervals into item_accuracy.csv (empty without
  it; person_decides items are marked there). There are no cut-offs. A
  given accuracy file without result rows is refused (`compare.py
  --results` writes one). make_map --accuracy writes the same item_accuracy.csv,
  and Se, Sp and PPV in rates.csv.
## The text of papers (`src/parse.py`)

- `methodtrace parse`: papers -> JSON or Markdown, for other programs. The
  fields and the use with an LLM: [docs/parsed_papers.md](../parsed_papers.md).
  It reads with `run.read_paper` and without a profile, which is the reading
  of `batch` with every bundled profile (none sets `pdf_reading`), and takes
  `find_papers`, `paper_ids`, `in_parallel`, `quality` and `reading_error`
  from batch.py. No record is judged or changed: a section
  starts at a heading record, or where part or section changes without one
  (`_sections`). `_floats` sorts the records of `tables_figures` by `float`,
  the number that both readers give each table and figure (labels can be
  missing, or the same for the parts of a continued table): the
  sentences of a table that are not in its label or caption are its notes, as
  are the cells with the role `note` (PDF); a
  caption without cells is a table when its label is one of a table ("Table 1",
  "eTable 1", "Extended Data Table 1"; `TABLE_LABEL`), else a figure.
- `equations` come from the same `boxes` ([pdf.md](pdf.md#where-formulas-stand-srcpdf_equationspy)); `_equations`
  gives them the ids of their sentences.
- `marked` comes from them too: `mark_letters` looks for each sentence among the letters of its page, or of the
  article ([pdf.md](pdf.md#raised-and-lowered-letters-srcletter_markspy)). `text` stays as the rules see it.
- `pages`, `bbox` and `caption_bbox` come from the `boxes` of
  `run.read_paper`, a dict that only `parse` with JSON as output gives. Batch,
  run and Markdown do not look for the boxes of figures and captions; those of tables are
  always found, since tables.csv has them ([pdf.md](pdf.md#where-they-stand-srcpdf_boxespy)). The schema version is still 1:
  fields were added, none changed.
- `--out PAPERS.jsonl` (`parse_lines`) writes the same JSON, one paper on each line, in the order of the input; the rows of papers.csv go
  to `PAPERS_papers.csv`, since several such files can stand in one folder.
- Sentence ids count through the running text of the whole paper before
  `--parts` is applied, so they are the same in every output of one version.
- Nothing is left empty without a word: a paper without a Methods part has
  `methods_found` false, a line in the Markdown and one on stderr; a paper
  without text, or one that cannot be read, gets no file, an error in
  papers.csv, and (one paper) exit status 1.
- `_grid`: in Markdown a table has one header line (" / " between the header
  rows), a merged header is repeated over its columns, a merged body cell in
  its rows but not across its columns.

## Rates and maps

`src/make_map.py` reads the tables, groups the papers and writes the files; the
statistics are in `src/accuracy.py` (`--accuracy`) and `src/ppi.py`
(`--reference`), the heat maps in `src/map_svg.py` (own SVG, no plotting
library). For users: [docs/rates.md](../rates.md), with a table of the output
files. Formulas, reasons and simulations:
[docs/statistics.md](../statistics.md). Here is what the code does besides.

### Reading the tables

- The table given to `methodtrace map` may come from any tool:
  `make_map.plain_table` brings its cells to "1", "0", a score or "" (1.0 and
  0.0 as pandas writes them; NA and nan are empty) and finds the
  columns that are no items (no number from 0 to 1, or a group column with
  other values). Any other value stops: its paper would be left out unseen.
  `plain_reference` does the same for `--reference` and `--known` (1, 0,
  unclear, n/a or empty; no scores).
- Columns with scores (`scored`) go to PPI++ and the DSL input only; in
  rates.csv and cooccurrence.csv they have the number of papers and a note,
  differences.csv and the observed heat maps leave them out.
- In every mode a paper the batch could not read is left out, also when it was
  judged. A judged paper with no yes / no (unclear, n/a) counts as not judged
  (`judged_no_value`).
- A paper_id listed twice in the table or in `--papers`, or `--draws` below 1,
  is refused; a group value "nan" sorts as text.
- Tool items are lenient by default. person_decides items are noted.
- Every CSV has its columns written even when it has no rows (RATE_COLUMNS,
  PAIR_COLUMNS ...).
- methods_length is added from methods_words, for `--cooccurrence-by`.

### With an evaluation sample (`--accuracy`)

- Only items `not_corrected` gives no reason against are corrected: Se and Sp
  measured, Se + Sp > 1.
- Monte Carlo intervals have a seed per item and group (for
  `--cooccurrence-by` the group is part of it too), so each has its own draws.
  In differences.csv both groups share the draws of Se / Sp; a group with no
  paper read is named in the note. Draws that give no rate (Se + Sp <= 1) are
  left out of a difference, draws with phi undefined out of its interval, and
  both are counted in the note.
- `--known` (`combined`): only papers the batch could read count
  (`group_counts`), so known_papers is never more than papers. cooccurrence.csv
  does not use it: these papers are corrected like the others, and the note of
  each corrected pair says so.
- The checks of the assumptions are in `annotation/compare.py`. `--by` flags a
  difference of Se or Sp from the first group of 0.10 or more (DIFF_FLAG) with an
  interval that leaves out 0. `--pair-errors` works within the four groups of
  reference values (A yes / no x B yes / no), since the assumption is
  independence given the true values: an FN on one item with an FP on the other
  moves papers out of "both", and pooled errors can cancel. With `--strict`, tool
  items are checked in the columns `map --strict` corrects: a tool row counts
  only with use_basis stated, and a reference yes only with use_basis stated
  (else it is no), as in the strict results; the `mode` column says which.

### Figures, paper flow and the record of a run

- `src/rates_svg.py` draws from the rows that are written to the CSV files, so a figure cannot
  differ from its table. `forest_svg` has one row per item, `panels_svg` one small
  chart per item with the groups side by side. The axis of rates is always 0% to 100%; that of
  differences and means comes from the numbers. Two kinds of dots differ in
  fill and size, not only in color, for print.
- `run_record.paper_flow`: a paper is read when the tool has a value for any item, and judged
  when it is in the reference and read. With `--eligible` a value is only needed for the
  papers judged eligible. Of a reference that has only the column on eligibility, screening.csv is
  made; without a screening it is refused.
- `run_record.write_record` takes folders out of the options and messages, so that a
  published record does not show a user's name. `out` and `jobs` are left out: they do not change
  the results. `tee_errors` keeps what `map` writes to standard error.

### With a judged random sample (`--reference`)

| File | Functions in ppi.py |
|---|---|
| rates_ppi.csv | `ppi_mean`; `ppi_stratified` with `--strata`; `ppi_cluster` for the `cluster_` columns |
| differences_ppi.csv | `ppi_difference`, `ppi_cluster_difference` |
| rates_ppi.csv, differences_ppi.csv with `--eligible` | `ppi_among`, fed by `split_among`; `ppi_cluster_among` for the `cluster_` columns |
| screening.csv | `screening` |
| means_ppi.csv, mean_differences_ppi.csv with `--numbers` (`map_numbers.py`) | `ppi_number`, `ppi_number_difference`; `ppi_stratified` for `share_with_number`; `ppi_cluster_number`, `ppi_cluster_number_difference` for the `cluster_` columns |
| cooccurrence_ppi.csv, cooccurrence_by_ppi.csv | `ppi_pair`; the heat maps come from the same `heatmap_svg` through `with_ppi` |
| dsl_input.csv | `dsl_rows` |

- Fewer than MIN_LABELLED (10) judged papers in a group, or in one of its
  strata: no rate. For a pair of items a paper counts as judged only with both
  reference values.
- PPI++ and Cluster-Robust PPI++ are written here, not taken from the authors'
  packages, which are no dependencies. The point estimate of `ppi_mean` was
  checked against ppi_python: the same within 0.001 (it estimates lambda
  slightly differently). `ppi_cluster` was checked against ppi_py: the same but
  for how it centres the values, which matters in small samples only. Its lambda takes
  the rate of the judged papers (lambda 0), not that at 1 as the paper does: with the latter it can
  grow by itself when the tool finds more in the papers not judged.
- Ours, not part of the published methods: the small-sample term 2/n^2
  (`PSEUDO`; `_PAIR_PSEUDO` for pairs), and in `_cluster_interval` G / (G - 1),
  that term by effective clusters and the t quantile (`_t_quantile`, a series,
  so that no package is needed). For a difference each group has its own G / (G - 1).
  In `ppi_among` and `ppi_number` lambda is at most 1 when the tool's 0 / 1 value of
  the divisor varies (`_among`). In `ppi_number` that term has the size of the
  differences of the judged numbers (`_square_difference`), never of the tool's
  unless the judged ones are all equal.
- `--eligible` with "unclear" for the item: the known eligible papers are
  counted for the unclear ones (`ppi_among`), and `_with_unclear` adds the
  variance that such counts hide. Do not take the variance from the raised
  counts alone.
- `--strata`: one lambda for all strata (`_tuning`). The strata's rates are
  weighted before they are kept within 0 and 1 (raw_rate), so errors of strata
  near 0 or 1 can cancel. The variance has a part for the strata's shares of the
  papers, which are estimates too (`_between`, also for pairs, `--eligible` and
  `--numbers`; `ppi_cluster` has it in its sums). A stratum with no paper read has weight 0 and is left
  out; one stratum left is plain PPI++. Without the option a note on stderr says
  that a simple random sample is assumed. The sample alone has the normal
  interval then, since Wilson's is for one sample.
- `--cluster` (`clusters_of`): the columns are empty without the option. A paper
  with an empty value is a cluster of its own. Fewer than MIN_CLUSTERS (10)
  effective clusters: no interval; the warning of `cluster_note` uses MIN_RARE
  (5), in either group for a difference. cooccurrence_ppi.csv and dsl_input.csv
  do not use the option.
- `--dsl`: sample_prob comes from `--sample-prob-column` of --papers (each value
  of a paper read must be a number above 0 and at most 1), from `--sample-prob`
  (not both; neither with `--strata`), from the judged share of each `--strata`
  group, or from the judged share (printed), always over the papers read. A
  stratum or table with no judged paper is refused. ITEM_sample_prob is empty
  where no judged paper has a yes / no for the item. --papers columns named like
  ours (sample_prob, an item) are left out. The tool fits no regression.

### Heat maps

- Share of both on one scale; phi on a diverging one (BLUE_ARM / RED_ARM, grey
  midpoint).
- A hatched cell is a pair that cannot be corrected or whose (corrected) phi is
  not defined; the tooltip says which.

## Export and viewer

- `src/export_json.py` (`methodtrace export`): a batch output folder ->
  one JSON file (format `methodtrace-review`, `schema_version` 5: 5 added the level of
  a table; 4 added
  file_sha256, file_size, places and tables, and has the file's name without its folder, which
  can hold a person's name; 3 has se,
  sp and ppv on each mode of an item, where 1 and 2 had tiers; 1 had no
  values and no table / row / col on evidence; layout in its docstring) and / or, with --html, the viewer with the data
  inside (`<script id="embedded-data" type="application/json">`, every "<"
  written as "\u003c"). Judgements are made again from the hits with judge.py, so
  they equal paper_item_table.csv; each points to its hit rows, and
  matching rows not counted for a suspected negation are listed apart
  (negated_evidence). spans = offsets of the `match` texts in the
  sentence. A change to the layout needs a new schema_version, and the
  viewer must refuse versions it does not know.
- `src/pdf_places.py`: where the evidence sentences of a paper stand in its
  PDF, for the marks in the viewer. The hits have the page of a sentence,
  not its place, and the sentence is made of tidied lines. So it is looked
  for by its letters and digits alone (`letters`; those of a font without letters as the
  reader has them, `PdfDoc.signs`): in one piece (`_whole`;
  where the words stand on the page more than once, whole words first, then
  the place with the same `NEAR` letters before and after), else in pieces
  of `PIECE` letters or more, on this page and the next: the longest first, then
  what is before it before it, and the rest after it
  (`_pieces`; when `ENOUGH`, 60%, of the letters are found). A place has a
  box for each line, as shares of the page as it is shown
  (`pdf_boxes.on_page`: turned and cut), so the viewer needs no units. Text
  outside the visible page has no place. The file is opened only when its
  SHA-256 is the one that the batch wrote and it has evidence (`add_places`). It takes about
  0.07 seconds a paper.
  With `--tables` each paper has the tables of tables.csv (`_tables_by_paper`;
  opt-in, since they make the file several times larger). A new table starts
  where the paper, name, page, box or caption changes, or where row and column
  go back (two cells of one place are parts of a cell): tables without a caption can have the same name on one page.
- `viewer/pdfjs/`: PDF.js 3.11.174 (npm `pdfjs-dist`, `build/`; Apache
  License 2.0), unchanged: `tests/test_places.py` has the SHA-256 of the
  files. Not a newer version: 4 and later have only ES modules, whose worker
  does not start in a page opened from a file. `getDocument` is always
  called with `isEvalSupported: false` (CVE-2024-4367, fixed in 4.2).
  `export --html` puts both files into the page as JSON strings when a paper
  is a PDF; `viewer/index.html` by itself loads them from the folder. On the web site they are in the page
  too (`html_page(None)`): a worker from an address of its own is under the policy that file is sent with,
  and GitHub Pages sends none; one made inside the page is under that of the page.
  All PDFs share one `PDFWorker`, given to `getDocument`. Not through
  `GlobalWorkerOptions.workerPort`: it is then destroyed with each PDF, and when papers
  were changed quickly the next one gave an error or never appeared.
- `viewer/index.html`: the browser viewer (one static file,
  MIT; packaged as methodtrace.viewer with PDF.js). By paper / by item,
  definitions, evidence with marks and context, Se / Sp / PPV, a person's check
  per paper and item (localStorage, exported as CSV). Text from the
  JSON is put in with textContent only (never innerHTML): it comes from
  papers. Choosing the same file again reloads it; a paper that could
  not be read says so, not "No Methods heading found" (worded for any
  profile: only one that reads the Methods alone then reads the text
  before the first heading). The PDF pane: the person chooses the files, `findPdf`
  takes the one with the SHA-256 in the JSON (by name first, then those of the same size), else
  one of the same name with a warning; pages near the visible part are drawn, others
  taken away. The Content-Security-Policy lets no request leave the page. A file
  chosen is read when its paper is shown and kept nowhere. The tab "Tables" is there
  when the JSON has tables: `gridOf` lays the cells out by row, column and span, and
  shows every cell even where spans overlap (a wrong reading must be seen, not
  hidden). The notes on tables are kept beside the others, under the paper, the
  table's number, name and page, and exported as a file of their own. The marks
  in the PDF are those of the view on the left (`layMarks`): sentences or tables. They are kept as shares
  of the page as the PDF shows it and turned with it (`setMark`). `tests/test_export.py` and
  `tests/test_places.py` check the JSON and the embedded page, `tests/viewer_browser.js`
  the script in three browsers ([development.md](development.md)).

## Rule book

- `src/rulebook.py` (`methodtrace rulebook`): profile + its items file
  (chosen as in batch) ->
  a Markdown rule book for people (docs/rulebook_ts.md for the thematic synthesis
  profile). Per item: label, reported_if / not_if, and what the tool
  counts (patterns split into top-level alternatives, unless / near /
  reference_pattern / unless_list, negation), with the comments of the
  profile as notes. Notes are found by the indentation path of the line
  below them (`profile_notes`): keep the profile's two-space layout and
  write a comment right above the entry, key or pattern it explains.
  A pattern that is one group, capturing or not (`\b(?:a|b)\b`), is
  split inside it. The word lists are tool_uses and those named in
  use_vocabularies; "Other dimensions" lists each dimension once and
  leaves out retired items. A profile without tools or without use words
  outside the items gets no "Tools" or "Other use words" section, and one
  whose items all name an entry or a use gets no "Other dimensions" (the tools
  are in their own section, never there). Group
  headings come from the items file's `group_titles`, else from
  GROUP_TITLES. A single phrase written as a string is shown whole.
  tests/test_rulebook.py fails if a rule book in docs/ is not up to
  date: after changing a profile or its items file, run
  `python src/rulebook.py thematic_synthesis --out docs/rulebook_ts.md` (and
  `python src/rulebook.py target_trial_emulation --out docs/rulebook_tte.md`,
  `python src/rulebook.py transparency --out docs/rulebook_transparency.md`,
  `python src/rulebook.py cerqual --out docs/rulebook_cerqual.md`). A
  profile with no negation (`negation_pattern: '(?!)'`) says so for
  each entry.
- export_json, make_map, compare, make_workbook and upgrade_workbook
  take `--items` as a file or a bundled name too. Without `--items`,
  export_json, make_map (the papers.csv next to the table) and compare
  (`--papers`) use the items file the batch recorded in papers.csv
  (`paths.items_for_output`; a given file other than the recorded one
  gets a warning); without a record, and always for make_workbook (but `--from-batch`) and
  upgrade_workbook, the default is items_transparency.yaml (the default
  profile): give `--items items_ts`, `--items items_tte` or
  `--items items_cerqual` for the other profiles.

## Reference-standard workbook

- `annotation/make_workbook.py` writes the workbook for recording the
  reference standard by hand: one row per paper and item of an items
  file (`--items`, default annotation/items_transparency.yaml). What belongs to one
  method comes from the items file's `annotation_guide`: the scope,
  extra notes (the Authors' contributions for TS checking items; the
  availability section for TTE), the "n/a" example and the example row.
  The columns tool_names and use_basis are added only when an item is
  in the tools group, analysis_step only with check_analysis_* items, so
  a TTE workbook has neither.
- `--from-batch RESULTS --sample N` (`src/sampling.py`) draws the papers
  for `map --reference` from the rows of paper_item_table.csv with a 1 or
  0: N, or N per value of `--strata` (all of a smaller one). The ids of a
  stratum are sorted and shuffled with the seed "SEED-STRATUM", and the
  strata take turns in the workbook, so a larger N keeps the first papers
  and their order. The strata column must be in the papers file: an item
  column is refused, because the list of the sample would show what the
  tool found. Written: the workbook, with the design in "How to use", and
  OUT_sample.csv (order, paper_id, file, stratum, stratum_papers,
  stratum_sample, sample_prob); neither file may exist. The items file is
  the recorded one (paths.items_for_output). compare.py leaves out the
  hits files of papers in `--papers` that are not in the workbook; any
  other file it cannot link stops it.
- `annotation/annotate.py` (`methodtrace annotate`) is the same work in the
  browser, on the page viewer/annotate.html (annotate.js). Its file is a CSV
  (`annotation/records.py`, `RecordsFile`): the columns of the Records sheet, then annotator, saved_at,
  file, file_sha256, items_file and items_version. records.py also has
  what the workbook and the page share (columns, choices, the options that
  draw a sample) and needs no openpyxl. compare.py takes a path that ends in .csv as this file.
- The page is apart from the viewer (index.html), and not a view of it, because a person who has
  seen the tool's results cannot give a reference standard: `Annotation.data`
  is all it gets, with no result, and without `tool_output` and `match` of the items.
- Each change is written at once: the whole file to `NAME.part`, which then takes its
  place. A file that was changed since it was last read or written (SHA-256) is not
  overwritten. The page keeps what could not be saved, says so, and sends the newest
  answer of each item again on "Try again".
- The server (http.server) listens on 127.0.0.1 and answers only requests with
  the random part of its address, its own Host and, if there is one, its own Origin:
  another web page open in the same browser can neither read nor write. A paper is asked for by
  its number, never by a path. The CSP, sent with the page and its scripts (for PDF.js's worker), lets them ask only this server; PDF.js runs
  with `isEvalSupported: false`, and only the text of an XML file is taken over.
- In annotate.js only `source` (load, paper, save) knows where the papers and answers are: the server,
  or `onePage` for `--html`. `write_page` puts the code, PDF.js and the list of papers and items into
  annotate.html, with a CSP that lets no request out. It leaves out answers, annotators and folders.
  The button for the CSV is coloured (`remind`) when `MANY_UNSENT` (20) answers are in no CSV, or any when all papers are done.
  The page keeps each answer in localStorage under its own `page_id` and writes a CSV with the columns of
  records.py, which `annotate` and `compare` read. What localStorage does not take (`unkept`) is in the CSV all the same;
  the page says so and asks before it is closed. A CSV that is opened gives the answers that are
  newer (`saved_at`) than those of the page.
- `--task` writes the same data (`task`) as JSON with a `schema_version`. The page on the web site
  is `one_page(None)`: it asks for a task file (`askTask`, `checkTask`) and keeps it in localStorage, to go on
  with it the next time. `TASK_VERSION` in annotate.js is the newest `schema_version` the page can use. annotate.py gives a task
  the lowest one that is enough for it: raise both when an older page could not use a new kind of task.
- Find in a PDF: the text of the pages as PDF.js gives it, in lower case, without hyphens and
  with each space or line end as one space. The marks are placed by the share of the characters in their piece of
  text, so in a wide letter they can be a little off.
- `outside_methods: true` in `annotation_guide` (or no `scope`) makes the page ask, after "no",
  whether the item is reported only outside the Methods.
- `eligibility: true` marks one item of an items file (`eligibility_item` in records.py, which refuses two).
  annotate.js asks for nothing else once it is "no" (`needed`), `workbook` says so in "How to use", and the `map` command
  that both print has `--eligible`.
- `kind: number` makes an item ask for a number (`judge.number_items`; no other kind, and not with `match` or
  `eligibility`). The answer stays yes / no / unclear / n/a, so everything on `reported` works as for other items, and
  the number is in the column `value`, in one form (`tidy_number`; `tidyNumber` in annotate.js does the same). `tidy_numbers` is where files are
  read: a yes without a number counts as not answered, a number without an answer as a yes. The page shows the field after "yes" and counts
  the item as done when it is filled (`complete`). In a workbook the cells of `value` are text, because Excel keeps a typed "48%" as 0.48.
  A CSV of an older release has no column `value` (`records.LATER`) and is read all the same.
  A task with such an item has `schema_version` 2, which the page of an older release refuses.
- `compare --values` (`compare_numbers`) uses `number_errors` and `in_short` of `src/map_numbers.py`, so that `compare` and `map --numbers`
  count the same. `reference_numbers` writes `none` for a paper judged not eligible; `compare` leaves these papers out.
- Final answers of several people (`annotation/agree.py`): `Judge` reads the file of one person (through
  `compare.read_records`, so a workbook too), `settle` says how an item becomes final, and `final_rows` makes the
  CSV: the columns of records.py plus `decision_columns(people)` (`settled_by`, `person1_annotator`,
  `person1_reported` ...). `RecordsFile` keeps these columns when it finds them, `annotate` gives them to the page as `decide`,
  and annotate.js then asks for what is `discussion` only (`settled`, `listed`, `needed`). A task for a page without the
  server also has `final`: the answers that are settled, which go into its CSV unchanged.
- Evidence from the paper (annotate.js): over the picture of each PDF page lies its text, unseen, set by PDF.js
  (`renderTextLayer`), so that it can be selected. A drag with the mouse is our own (`letterAt`): from the
  nearest letter to the nearest letter, because browsers select nothing, or all from the
  top of the page, when a drag starts in a margin. `joined` makes one line of the words.
- `definition` (records.py) is a short SHA-256 of the label, `reported_if`, `not_if` and `kind` of an item. The CSV
  has it in each row, so `annotate`, `upgrade_workbook.py` and "Open CSV..." can say which
  answers were given to another definition. All three only mark them.
- `annotation/upgrade_workbook.py` (`plan` for both kinds of file; `upgrade_csv` for a CSV, without openpyxl) copies
  the filled cells by column name into the new workbook's columns.
