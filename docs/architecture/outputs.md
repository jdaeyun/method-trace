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
- `src/batch.py`: many papers (files or folders) -> OUT/hits/*.csv,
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
  written in papers.csv and the batch goes on (`--stop-on-error` to stop). The profile is read once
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
  bomb is "not read", not a full memory; in docx / pptx a tab or line break is a space, and a text
  box is a paragraph of its own, read once: not inside its anchor
  paragraph and not again from mc:Fallback), PDF through pdf_text.extract_sentences (parts set to
  "supplement"), .txt, old Office formats through LibreOffice when it
  is installed (a separate process with its own user profile, so
  conversions can run at the same time, given the file's full path;
  otherwise "not read"); a paper's supplement folder is found from one
  listing of the folder (kept while the folder is unchanged); images are
  not read (OCR on hold); peer
  review files are left out. corpus/media_text.py uses the same readers
  and adds OCR. On the PMC check papers every item a person had found
  only in a supplement was flagged, but most flags were checklist
  wording, tables of the included studies or search strategies.
  QC flags (doubtful PDFs are read
  as usual and marked, not left out): papers.csv gets the QC columns of
  src/pdf_quality.py (`qc` ok / check, `qc_reasons` and the numbers)
  for each PDF, empty for XML (the text checks are made on the PDF
  already open for the sentences, pdf_doc.py); qc_review.csv lists the papers with
  `qc` = check (and files that could not be read). The tables of each
  PDF are always collected for the check (it costs almost nothing);
  "tables not rebuilt" is a reason only when the profile reads table
  cells (`table_text: cells`) or values are asked for, because on the
  check sets 23 of 194 PDFs have such tables (mostly "continued"
  parts) that do not matter to the thematic-synthesis profile. On the
  194 check-set PDFs no PDF is flagged (largest odd share 0.9%,
  unmapped 0.3%, picture pages 4%, fewest characters a page 2139);
  the limits (2%, 2%, half the pages, 300 a page) were set above that
  spread and on made-up PDFs. A picture page is one with almost no
  text whose pictures cover over half of it together (a scan stored
  as strips counts). Two reasons from the words (PDFs of 500 words
  or more; columns qc_english_words, qc_shifted_words):
  "not in English?" when under 5% of the words are common English
  words (the, of, and, ...; an English paper has about a fifth), and
  "garbled text (letters shifted)" when the words that are a common
  word with each letter moved 3 on ("wkh", "ri") are 10% or more of
  the common words (a font whose codes are off: no odd character, no
  Unicode error). The profiles' rules are written for English papers.
  No check-set PDF has either reason.
  `--tables` (for later profiles
  that read values from tables, e.g. I² in a meta-analysis or the
  protocol table of a target trial emulation) writes tables.csv: one
  row per cell (run.TABLE_COLUMNS: table label, page, row, col, spans,
  role header / body / note, column heading, row label, text, caption,
  file_sha256, tool_version). Nothing is judged or counted; matching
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
  measured error: batch.py --accuracy (compare.py results) writes
  item_tiers.csv (tier, Se, Sp, PPV) and a tier column in
  paper_items.csv; without it the tier is
  not_measured, or person for person_decides items. A given accuracy
  file without result rows is refused (`compare.py --results` writes
  one). make_map writes the
  same item_tiers.csv and PPV next to Se / Sp.
## Rates and maps

- `src/make_map.py` (with `src/accuracy.py` for tiers and corrections
  and `src/map_svg.py` for the heat maps): paper_item_table.csv -> rates.csv (raw + Wilson CI;
  tier from compare.py results on an evaluation sample; Rogan-Gladen
  corrected rate with Monte Carlo CI for tiers auto / map, Jeffreys beta
  draws, seed per item and group), rates by `--by` columns (of
  `--papers` or of the table), cooccurrence.csv and cooccurrence.svg
  (heat map, own SVG, no plotting library). Tier cut-offs are constants
  at the top of accuracy.py (TIERS). Tool items lenient by default. Co-occurrence corrected for pairs of auto / map items: the 2x2 table is inverted through each item's
  error matrix, assuming errors independent given the true values;
  share of both kept within its Frechet bounds, margins = the corrected
  rates; Monte Carlo CI (Dirichlet for the table, Jeffreys beta for
  Se / Sp; draws with phi undefined counted in the note);
  cooccurrence_corrected.svg. `--reference` (compare.py
  --reference-table): papers with a reference value counted by it, the
  others corrected (`combined`); their share is drawn from its Jeffreys
  beta in the intervals (superpopulation). Only papers the batch could
  read count (`group_counts`), so reference_papers is never more than
  papers.
  differences.csv: group minus first
  group with shared Se / Sp draws (a group with no paper read is named
  in the note; `compare.py --by` checks the shared Se / Sp on a
  reference standard: Wilson intervals per group, Newcombe's hybrid
  score interval for the difference from the first group, flagged at
  |difference| >= 0.10 (DIFF_FLAG) with an interval that leaves out 0). A warning if the accuracy file has
  fewer than 80 papers (MIN_SAMPLE). cooccurrence_phi(_corrected).svg: phi on
  a diverging scale (BLUE_ARM / RED_ARM, grey midpoint). --cooccurrence-by
  (cooccurrence_by.csv; the group is part of the random seed, so each
  group has its own draws); methods_length added from methods_words.
  `--ppi` (needs `--reference`; `src/ppi.py`): rates_ppi.csv, PPI++ (Angelopoulos et al. 2023) per
  item and group: rate = lambda x mean of the tool over the papers not
  judged + mean of (reference - lambda x tool) over the judged ones; lambda
  = cov(reference, tool) / ((1 + n/N) var(tool)), kept within 0 and 1
  (lambda 0 = the sample's own rate, so never wider than it); normal 95%
  interval from lambda^2 var/N + var(reference - lambda tool)/n (with one
  unjudged paper, var of all the tool's values), kept within 0 and 1;
  an estimate outside 0 and 1 is set to the nearer end and the note
  says so, as it does for an interval of no width. A judged paper the tool could not read is left out.
  Fewer than MIN_LABELLED (10) judged papers in a group: no rate. The
  tier is shown but not used; person_decides items are noted.
  Assumes the judged papers are a random sample of the table's
  papers. Checked against the authors' package (ppi_python, not a
  dependency): same point within 0.001, interval ends within 0.003 (it
  estimates lambda slightly differently); in simulation with 40 judged
  and 500 other papers coverage was close to 95% (about 0.93, as for
  the sample's own normal interval) and the interval about a third
  narrower. When every judged paper has the same reference value (none
  reports the item, or all do), lambda is 0 and both normal intervals
  would have no width: both are then the sample's Wilson interval and
  the note says so (a coverage simulation found these zero-width
  intervals behind all the misses for a rare item with 25 to 50
  judged papers; see [docs/ppi_coverage.md](../ppi_coverage.md)). With fewer than FEW_MINORITY
  (5) judged papers with the item (or without it) the normal interval
  can still be too narrow: the note says so. When no judged paper has
  the tool and the reference disagreeing, the variance of the
  correction term (var_L(reference - lambda * tool) / n) is at least 1/n^2:
  the variance one disagreement among n papers gives with
  lambda = 1, so zero and one disagreement give about the same width; the
  tool's error in the sample is unseen, not known to be zero. It is a
  finite-sample floor of order 1/n^2 (the variance is of order 1/n), so
  large-sample behaviour is unchanged; the result has `floor` and the
  note says so. Widening such intervals to
  the Wilson interval was tried and dropped: it gave back most of the
  narrower interval for rare items. Other floors were simulated
  (lambda^2/n^2, 3 lambda^2/n^2) for small and large n and n/N: 1/n^2
  kept the overall coverage at or near 95% in nearly every case; a
  larger floor only widened intervals that already covered more than
  95%, and rare items (rate near 0.05) stay a little short whatever
  the floor (a limit of the normal interval, not of the floor), so
  1/n^2 was kept. `--strata COLUMN` (`ppi_stratified`):
  PPI++ within each stratum (its own lambda), rate = sum of W_h x rate_h
  with W_h = (n_h + N_h) / all papers, variance = sum of W_h^2 x var_h;
  the strata's rates are weighted before they are kept within 0 and 1
  (raw_rate), so errors of strata near 0 or 1 can cancel; a stratum with
  no paper read has weight 0 and is left out (one stratum left: plain
  PPI++); no rate if a stratum has fewer than MIN_LABELLED judged papers;
  the FEW_MINORITY note looks at the smallest stratum that uses the
  normal interval; lambda is left empty and `strata` gives the count. Without it a
  simple random sample is assumed (a note on stderr). In every mode a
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
  The co-occurrence does not use `--reference`: the pairs of papers in
  it are corrected like the others, and the note of each corrected pair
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
  one JSON file (format `methodtrace-review`, `schema_version` 2: values
  from values.csv per paper, table / row / col on evidence; 1 had
  neither; layout in its docstring) and / or, with --html, the viewer with the data
  inside (`<script id="embedded-data" type="application/json">`, every "<"
  written as "\u003c"). Judgements are made again from the hits with judge.py, so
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
  outside the items gets no "Tools" or "Other use words" section. Group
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
  gets a warning); without a record, and always for make_workbook and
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
  a TTE workbook has neither. `annotation/upgrade_workbook.py` copies
  the filled cells by column name into the new workbook's columns.
