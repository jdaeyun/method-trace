# Commands and outputs

One paper, a batch, the judgement per item, the map with corrected
rates, the export for the viewer and the rule book. The formulas of the
rates, corrections and intervals, with their assumptions, are in
[docs/statistics.md](../statistics.md).

The CSV files hold the text of papers as written. A spreadsheet may
read a cell that starts with "=", "+", "-" or "@" as a formula: import
them as text, or open them only from papers you trust. The workbooks
the corpus scripts write store such text as text, not as a formula.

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
  `paths.items_label`), paper_items.csv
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
  library; a part that unpacks to more than 200 MB is not read, so a zip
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
  letter, such as a list of terms). reading_tagged
  (yes / no) says whether the PDF calls itself tagged; it is no reason.
  Half of a
  paper's tables, two or more, are a reason ("doubtful tables"), under
  the same condition as "tables not rebuilt". Each sign was tried on its
  own: tables with it were wrong (against the XML) several times as
  often as others. Tried and left out: columns without a heading or with
  the same heading, rows without a label, long headings, two numbers in
  one cell (right too often).
  `--tables` (for later profiles
  that read values from tables, e.g. I² in a meta-analysis or the
  protocol table of a target trial emulation) writes tables.csv: one
  row per cell (run.TABLE_COLUMNS: table label, page, row, col, spans,
  role header / body / note, column heading, row group, row label, text, caption,
  file_sha256, tool_version, table_check). Nothing is judged or counted; matching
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
- `pages`, `bbox` and `caption_bbox` come from the `boxes` of
  `run.read_paper`, a dict that only `parse` with JSON as output gives: batch,
  run and Markdown do not look for boxes ([pdf.md](pdf.md#where-they-stand-srcpdf_boxespy)). The schema version is still 1:
  fields were added, none changed.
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

- The table given to `methodtrace map` may come from any tool:
  `make_map.plain_table` brings its cells to "1", "0", a score or "" (1.0 and
  0.0 as pandas writes them; NA and nan are empty) and finds the
  columns that are no items (no number from 0 to 1, or a group column with
  other values). Any other value stops: its paper would be left out unseen.
  `plain_reference` does the same for `--reference` and `--known` (1, 0,
  unclear, n/a or empty; no scores). Columns with scores (`scored`) go to PPI++ and
  the DSL input only; in rates.csv and cooccurrence.csv they have the
  number of papers and a note, differences.csv and the observed heat maps leave
  them out. Why, and the limit of lambda (`ppi._limit`): docs/statistics.md.

- `src/make_map.py` (with `src/accuracy.py` and `src/ppi.py` for the corrections
  and `src/map_svg.py` for the heat maps): paper_item_table.csv -> rates.csv (raw + Wilson CI;
  with `--accuracy` the Rogan-Gladen rate with Monte Carlo CI, Jeffreys
  beta draws, seed per item and group, for items `not_corrected` gives
  no reason against: Se and Sp measured, Se + Sp > 1), rates by `--by` columns (of
  `--papers` or of the table), cooccurrence.csv and cooccurrence.svg
  (heat map, own SVG, no plotting library). Tool items lenient by default. With
  `--accuracy`, co-occurrence corrected for pairs of such items: the 2x2 table is inverted through each item's
  error matrix, assuming errors independent given the true values;
  share of both kept within its Frechet bounds, margins = the corrected
  rates; Monte Carlo CI (Dirichlet for the table, Jeffreys beta for
  Se / Sp; draws with phi undefined counted in the note);
  cooccurrence_corrected.svg. `--known` (needs `--accuracy`; same form
  as compare.py --reference-table): papers with a known value counted by it, the
  others corrected (`combined`); their share is drawn from its Jeffreys
  beta in the intervals (superpopulation). Only papers the batch could
  read count (`group_counts`), so known_papers is never more than
  papers.
  differences.csv: group minus first
  group with shared Se / Sp draws (a group with no paper read is named
  in the note; `compare.py --by` checks the shared Se / Sp on a
  reference standard: Wilson intervals per group, Newcombe's hybrid
  score interval for the difference from the first group, flagged at
  |difference| >= 0.10 (DIFF_FLAG) with an interval that leaves out 0). cooccurrence_phi(_corrected).svg: phi on
  a diverging scale (BLUE_ARM / RED_ARM, grey midpoint). --cooccurrence-by
  (cooccurrence_by.csv; the group is part of the random seed, so each
  group has its own draws); methods_length added from methods_words.
  `--reference` (compare.py --reference-table of a random sample of the
  table's papers; `src/ppi.py`): rates_ppi.csv, PPI++ (Angelopoulos, Duchi and Zrnic 2026) per
  item and group: rate = lambda x mean of the tool over the papers not
  judged + mean of (reference - lambda x tool) over the judged ones; lambda
  = cov(reference, tool) / ((1 + n/N) var(tool)), kept within 0 and `_limit` (1 for 0 / 1 values, 1 / (largest - smallest) for scores)
  (lambda 0 = the sample's own rate); normal 95% interval from
  lambda^2 var/N + var(reference - lambda tool)/n + 2/n^2 (with one
  unjudged paper, var of all the tool's values), kept within 0 and 1;
  an estimate outside 0 and 1 is set to the nearer end and the note
  says so. A judged paper the tool could not read is left out.
  Fewer than MIN_LABELLED (10) judged papers in a group: no rate.
  person_decides items are noted. With `--by`, differences_ppi.csv
  (`ppi_differences`, `ppi.ppi_difference`): each group minus the first,
  variances added, each group corrected by its own judged papers.
  Assumes the judged papers are a random sample of the table's
  papers. The point estimate was checked against the authors' package
  (ppi_python, not a dependency): the same within 0.001 (it estimates
  lambda slightly differently). The term 2/n^2 (`PSEUDO`) is ours: with
  0 / 1 values and an accurate tool, none or a few of the judged papers
  show a disagreement, and the plain variance is then 0 or far too
  small; the same happens when none, or all, of them have the item. It
  is added always, so there are no
  special cases. The sample alone (sample_rate) has the Wilson interval;
  `gain` = (its width / the PPI++ width)^2 (`_gain`), empty when the PPI++
  interval has no width, and the note says when it is below 1. With
  `--strata` the sample alone has the normal interval with the same term,
  since Wilson's is for one sample. The term replaces a floor
  of 1/n^2 for no disagreement and the Wilson interval for a one-valued
  sample, which left the interval too short with one to a few
  disagreements in a large corpus. Formula and simulation:
  [docs/statistics.md](../statistics.md),
  [docs/ppi_coverage.md](../ppi_coverage.md). `--strata COLUMN`
  (`ppi_stratified`): PPI++ within each stratum, with one lambda for all
  strata (`_tuning`), rate =
  sum of W_h x rate_h with W_h = (n_h + N_h) / all papers, variance =
  sum of W_h^2 x var_h with the small-sample term 2 sum W_h^3 / n_h^2
  (2/n^2 for strata judged in proportion, not one term per stratum;
  why: docs/statistics.md); the strata's rates are weighted before they are
  kept within 0 and 1 (raw_rate), so errors of strata near 0 or 1 can
  cancel; a stratum with no paper read has weight 0 and is left out (one
  stratum left: plain PPI++); no rate if a stratum has fewer than
  MIN_LABELLED judged papers; `strata` gives the count. Without it a simple random sample is assumed (a note on stderr).
  `--cluster COLUMN` (`clusters_of`, `ppi.ppi_cluster`): Cluster-Robust
  PPI++ (Broska and Howes 2026) beside the plain estimate, in the
  columns clusters, clusters_effective, cluster_rate, cluster_ci_low,
  cluster_ci_high and cluster_lambda (cluster_difference and its ends in
  differences_ppi.csv; empty without the option). Each paper's error is
  added up within its cluster (`sums`), and the variance is the sum of
  their squares; `ppi_cluster_difference` subtracts the two groups' sums
  cluster by cluster first. `_cluster_interval` has what is ours:
  G / (G - 1), the small-sample term 2 / (n x effective number of judged
  clusters), which is 2/n^2 when every judged paper has its own cluster,
  and the t quantile of the effective number of
  clusters less 1 (`_t_quantile`, a series, so that no package is
  needed). Fewer than MIN_CLUSTERS (10) effective clusters: no interval;
  a warning in the note (`cluster_note`) when the effective clusters times
  the rate of the rarer value (yes or no) are fewer than MIN_RARE (5), in
  either group for a difference. A paper with
  an empty value is a cluster of its own. Checked against the authors'
  package (ppi_py, not a dependency): the same but for how it centres the
  values, which matters in small samples only. cooccurrence_ppi.csv and
  dsl_input.csv do not use the option. Why and simulation:
  docs/statistics.md. In every mode a
  paper the batch could not read is left out, and a judged paper with
  no yes / no (unclear, n/a) counts as not judged (`judged_no_value`).
  Results of that simulation:
  docs/ppi_coverage.md (optimistic, development sample). `--dsl` (needs `--reference`): dsl_input.csv, one row per
  paper the batch could read (paper_id, labelled, sample_prob, then per
  item ITEM = reference value or empty, ITEM_labelled = 1 when the
  reference gives yes / no, ITEM_sample_prob, ITEM_pred = tool value;
  then the --papers columns) for the `dsl` R package (Egami et al.
  2023); sample_prob from `--sample-prob-column` of --papers (each value
  of a paper read must be a number above 0 and at most 1),
  `--sample-prob` (not both; neither with `--strata`), the judged share
  of each `--strata` group, or the judged share (printed), always over
  the papers read; a stratum or table with no judged paper is refused
  (sample_prob 0). ITEM_sample_prob = sample_prob x the share of the
  judged papers (of the stratum) with a yes / no for the item (unclear
  and n/a missing at random, as in PPI), empty where that share is 0; --papers columns named like ours (sample_prob, an
  item) are left out. The tool fits no regression.
  With `--reference`, cooccurrence_ppi.csv (`ppi_cooccurrence`,
  `ppi.ppi_pair`; per group in cooccurrence_by_ppi.csv; heat maps
  cooccurrence_ppi.svg and cooccurrence_phi_ppi.svg, drawn from the
  same `heatmap_svg` through `with_ppi`): share of both, conditional
  shares and phi (Fieller intervals, `_ratio_interval`; for phi the ratio
  (both - a b) / sqrt(a (1 - a) b (1 - b)) with the delta method, within
  -1 and 1) from three PPI++ means and their covariance; no independence of errors assumed. A paper
  counts as judged only with both reference values.
  cooccurrence.csv does not use `--known`: the pairs
  of papers in `--known` are corrected like the others, and the note of each corrected pair
  says so. Draws that give no rate (Se + Sp <= 1) are left out of a
  difference and counted in its note. A paper_id listed twice in the
  table or in `--papers`, or `--draws` below 1, is refused; a group
  value "nan" sorts as text. Every CSV has its columns written
  even when it has no rows (RATE_COLUMNS, PAIR_COLUMNS ...). In the
  heat maps a hatched cell is a pair that cannot be corrected or whose
  (corrected) phi is not defined; the tooltip says which.
  `compare.py --pair-errors` checks the independence on a reference
  standard, within the four groups of reference values (A yes / no x
  B yes / no), since the assumption is independence given the true
  values: errors on both (one-sided, at least as many) and the papers the
  tool finds both items in (tool_both against tool_both_expected, the
  tool's yes / no counts per group fixed; two-sided, summing the outcomes
  no more likely than the one seen), since an FN on one item with an FP
  on the other moves papers out of "both" and pooled errors can cancel.
  With `--strict`, tool items are checked in strict mode, the columns
  `map --strict` corrects: a tool row counts only with use_basis
  stated, and a reference yes only with use_basis stated (else it is
  no), as in the strict results; the `mode` column says which.
## Export and viewer

- `src/export_json.py` (`methodtrace export`): a batch output folder ->
  one JSON file (format `methodtrace-review`, `schema_version` 3: se,
  sp and ppv on each mode of an item, where 1 and 2 had tiers; 1 had no
  values and no table / row / col on evidence; layout in its docstring) and / or, with --html, the viewer with the data
  inside (`<script id="embedded-data" type="application/json">`, every "<"
  written as "\u003c"). Judgements are made again from the hits with judge.py, so
  they equal paper_item_table.csv; each points to its hit rows, and
  matching rows not counted for a suspected negation are listed apart
  (negated_evidence). spans = offsets of the `match` texts in the
  sentence. A change to the layout needs a new schema_version, and the
  viewer must refuse versions it does not know.
- `viewer/index.html`: the browser viewer (one static file, no
  libraries, MIT; packaged as methodtrace.viewer). By paper / by item,
  definitions, evidence with marks and context, Se / Sp / PPV, a person's check
  per paper and item (localStorage, exported as CSV). Text from the
  JSON is put in with textContent only (never innerHTML): it comes from
  papers. Choosing the same file again reloads it; a paper that could
  not be read says so, not "No Methods heading found" (worded for any
  profile: only one that reads the Methods alone then reads the text
  before the first heading). `tests/test_export.py` checks the JSON and the embedded page;
  look at the page in a browser after changing it.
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
- `annotation/upgrade_workbook.py` copies
  the filled cells by column name into the new workbook's columns.
