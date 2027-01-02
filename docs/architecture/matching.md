# Matching

From sentences to hits: `src/paper.py`, `src/profile_options.py`,
`src/matcher.py`, `src/citations.py`, and how rules are written and tried:
`src/phrases.py`, `src/shared_patterns.py`, `src/explain.py` and `src/check_rules.py`. The
decisions behind these rules are in [scope.md](scope.md).

## Modules

- `src/matcher.py`: searches a list of sentences and writes a CSV. One
  row per sentence and item; if an item matches twice in a sentence,
  the matches are joined with "; ". Stage items come from the `stages`
  list in the profile. `assign_use` gives tools their use. `keep_parts`
  filters rows by part. `reference_pattern` and `pattern_if_listed`
  follow the item's `case_sensitive`, like its `pattern`. Patterns are
  compiled once (`rx` is cached, up to `RX_CACHE_SIZE` patterns: every
  pattern of several profiles), for batch runs.
- `src/paper.py` (`Paper`): the sentences of one paper for the matcher:
  texts (as matched; superscripts as plain digits), pages, sections,
  parts, headings, the sentence dicts of run.read_paper (records) and
  meta (paper_id, file, file_sha256). run.run makes one
  (`Paper.from_records`) and gives it to search() and
  citations.citation_rows(); matcher.hit_row takes page, part and
  CELL_FIELDS (table, row, col) from it, so a new per-sentence column
  needs only the reader and matcher.COLUMNS. search() still takes a
  plain list of sentences (tests, matcher.py as a script).
- `src/profile_options.py`: the profile options that change reading and
  matching, in one place: TABLE_TEXT, PDF_READING, PART_NAMES and
  SCOPE_RULES (every scope_rules key with its default; lookback /
  lookahead_sentences required). Code reads scope rules with
  `scope_rule(profile, key)`, never with its own default.
  `check_options` (called by matcher.load_profile) refuses unknown
  table_text, pdf_reading keys or values, unknown scope_rules keys, bad
  bracket_isolates_negation_dimensions and bad entry `parts` /
  `not_parts`. A new option: add it here first. run.TABLE_TEXT /
  run.PDF_READING are the same tuples.
- `src/phrases.py` (`methodtrace phrase`): phrases as a simpler way to
  write patterns, in the profile itself. Keys: `phrases` (dimension
  entries, with or instead of `pattern`; stages, with exact_patterns;
  tool_uses and every list named in use_vocabularies, such as
  checking_stages, with patterns: profile_options.use_vocabularies;
  `values` entries), `unless_phrases`, `near_phrases`. An empty list is
  refused (it would match every sentence). matcher.load_profile turns
  them into patterns (`expand_phrases`) and removes the phrase keys, so
  the matcher is unchanged; a profile without phrases is read exactly
  as before. One phrase may be given as text instead of a list;
  anything else that is not a list of text is refused. Syntax: space =
  spaces or hyphens, `word*` any ending, `a/b` any one, `[word]`
  optional, `...` up to 5 words in the sentence (`...N`, only between
  two words that must be there; a skipped word holds no hyphen or dash,
  so "well-known" is two words: a word that could hold one backtracked
  exponentially on a run of hyphens), word edges at both ends.
  Rewriting an existing regex as phrases is a rule change: test it on
  the check sets like any other. The rule book shows phrases as written
  with their pattern.
- `src/shared_patterns.py`: patterns written as lists of alternatives, and `shared_patterns`, pieces that patterns name as `{{name}}`.
  `join_patterns`, called by matcher.load_profile after check_shape and before check_options, puts them together and removes
  `shared_patterns`, so everything after it sees one pattern in one line, as it always did. It goes through the same keys as
  `profile_options.patterns`: ENTRY_PATTERNS, PROFILE_PATTERNS, SCOPE_PATTERNS, dimension_sections, unless_list, values, stages
  and use word lists (object_lead and object_stop too). A new key with a pattern goes into both. Refused, with the place: an unknown name, a piece
  that names itself, an empty list, a member that is not text (YAML reads a bare `NO` as false), `{{ name }}` with spaces, and a piece
  with several alternatives that is not in brackets, or any piece with `*`, `+`, `?` or `{` after it.
  A comment in `config/profiles/transparency.yaml` that begins with a quoted example, or has one after a colon, is checked:
  `methodtrace check`, and `tests/test_transparency_profile.py`, try the examples on the pattern below it (those after "(not" must not match).
- `src/explain.py` (`phrase --profile NAME --try SENTENCE`): what a profile makes of one sentence. Whether there
  is a hit is what `matcher.search` says; the reasons for none are asked with the matcher's own functions (`in_parts`,
  `in_scope`, `excluded`, `near_ok`, `negation_word`, and `keep_parts` for each dimension), so there is no second set of rules.
- `src/check_rules.py` (`methodtrace check PROFILE`): tries the examples a person wrote. Those of an item (`examples` in the items file:
  `counted`, `not_counted`; read by judge.examples_of) are split into sentences and go through `search`, `keep_parts` and `found_rows`, or
  `extract_values` and `paper_line` for a number, as in a run; so there is no second set of rules. The part comes from `part`, or from `section` by
  section_names.common_part; without either the example is tried in every part the profile reads (for a number: of its `order`), and counts if it counts in
  one. Those in comments (`in_comment`: a comment that begins with a quote, or has one after a colon; those in "(not ...)", up to its closing bracket, must not be found) are tried on the one pattern below
  (`pattern_at`, with the paths of rulebook.profile_notes). Exit status 1 if one does not come out as wanted, or if an active item has examples and the tool does not look for it (a number without `per_paper`). `batch` and `run` do not look at examples;
  the rule book shows them. `docs/rules_with_ai.md` has instructions to give to an AI; `tests/test_check_rules.py` takes the two files out of that page
  and tries them.
- `src/citations.py`: citations found through the reference list; see
  Citations below. It uses only public matcher functions: `excluded`
  (unless / unless_list), `near_ok`, `match_fields` (clause,
  stage and negation of a match at a position, the same for matches by
  name in search()) and `hit_row`. A change to how a match is judged
  goes in match_fields, so both kinds of rows follow it.

## Several matches in one sentence

- The same item twice: one row, the matches joined with "; ". Stages:
  if the matches point to different stages, the row's stage is
  `unassigned` with rule `multiple_matches:conflict`.
- A tool named twice (`merge_uses`): the same use twice keeps it (a
  stated use wins over one from context); two conflicts with other
  candidates are one conflict with all of them. Different uses: the tool did
  each step it is stated for ("Excel was used for screening; Excel was
  also used for data extraction"), so the stated uses (or, if none is
  stated, the uses from context) are joined with "|", rule
  `multiple_matches:all_uses`. A match whose use is unspecified adds
  nothing. Only when one of the matches is itself a conflict is the row
  `unassigned` with rule `multiple_matches:conflict`; its
  `use_candidates` then include the uses of the other matches.
- An item listed twice in a dimension (same name, other conditions or
  negation rule): the matches of all its entries make one row per
  sentence; `ignore_negation` is per entry. Citation numbers: only tool
  names (dimensions whose word list is tool_uses) are masked first.

## Conditions on an entry

- `sections: PATTERN`: the entry is tried only in sentences of a
  section whose title matches, and not on the heading line itself
  (transparency profile: the text of a "Funding" section, often a
  funder and an award number alone, counts unless it says there was no
  funding). `not_sections: PATTERN`: never in such a section (grants
  named under "Competing interests" are not the study's funding). The
  rule book shows both.
- `parts: [PART, ...]` and `not_parts: [PART, ...]`: only in, or never
  in, these parts of the paper (`in_parts`). A sentence without part
  information (a list of sentences given with no parts) is kept, and so
  is a sentence of a supplementary file (part "supplement", which has
  no parts of a paper; judge.supplement_item does the same); the
  part "unknown" (before the first heading that sets a part) is a part
  like the others, so it must be listed in `parts` to be kept. Part
  names are checked when the profile is loaded
  (profile_options.PART_NAMES), and an empty list is refused (it would
  mean every part). An entry outside its parts (or its sections) is
  also not counted as another tool named in the sentence (`named`, for
  tool uses).
  Transparency: "Funded by" is not counted in the introduction, results or
  discussion (other studies' funding), while "Study funded by" ("This
  work was supported by", or an author's initials: "A.B. was funded by
  the ... Foundation") counts in every part, and also under
  "Disclosures". Funding of the open-access fee alone does not count; a
  sentence that names the study's own funding beside the fee does.
  "Self-funded" is an entry of its own, so that it counts beside "no external funding".
  In a data availability section, a whole sentence that names no place for the data does not count. One that is cut (no full stop, as at
  the end of a column of a PDF) does, and so does "in a public repository": the rules look at one sentence at a time, and the name
  often stands in the next one. A paper that never names the repository is then counted wrongly.
  A registry number is not counted in the discussion (trials of others);
  "Registered" ("the trial was registered at ...") is.
  Money to an author's institution or an author's employer is a
  competing interest (`coi`), also under a "Funding" heading.
- `ignore_negation: true` turns the negation check off where the
  negation is part of the item (TTE availability: "data are not
  publicly available" is a statement of availability).

## Negation

- `negated`: a negation word in the clause, near the match
  (`negation_window`). It does not reach past `negation_breaks` (", and",
  ", but", ", so", " and ") when both sides are clauses
  (`negation_break_clause`), so "not searched, and EndNote was used"
  keeps EndNote. These breaks are separate from clause_delimiters, so
  uses do not change. The text before a break reaches back to the last
  break kept, so a list break before it does not hide a clause break
  ("titles and abstracts independently and excluded those that did not
  meet"). After a break with a comma the text after runs on over a bare
  " and " to the next break with a comma, so "not searched, and NVivo
  and EndNote were used" keeps NVivo too; a bare " and " still looks
  only to the next break. " and " without a comma changed no cell on
  the check sets; it is kept.
- Brackets: a match inside round or square brackets is negated only by
  a word inside them (citations: "no new codes were derived (Braun &
  Clarke, 2006)"). A match that is itself a whole bracket counts as
  inside it: numbered citations "[29]" and XML citations "(Braun et al.,
  2006)" ("We did not use [3]" is then not negated either; glued
  superscripts "derived,2" still are). On the check sets: 19 rows lost
  the negation flag, 2 unannotated cells 0 -> 1, no annotated cell
  changed. `scope_rules.bracket_isolates_negation: false` lets the
  clause around the brackets reach in, for profiles that name a measure
  in brackets after a negated sentence ("Heterogeneity was not assessed
  (I2)"). The thematic synthesis profile (tests/profiles/) keeps true: false wrongly
  negated 8 citation rows on the check sets (3 cells). Per dimension:
  `scope_rules.bracket_isolates_negation_dimensions: {dimension: bool}`
  overrides it for those dimensions ("stages" for stage items);
  matcher.load_profile refuses unknown dimensions; negated() takes the
  dimension (matcher, citations).

## Clauses, steps and uses

- Clause delimiters inside brackets (`scope_rules.bracket_keeps_clause`):
  true = a delimiter inside round or square brackets opened before it
  does not split (matcher.bracketed / clauses, citations,
  values.clause_end). For statistics in brackets in later profiles. The
  thematic synthesis profile has false: true changed no annotated cell
  and one unannotated tool use for the worse.
- Steps of different people: `scope_rules.agent_breaks` (agent phrases
  such as "by one reviewer") between two step cues stops them being
  joined.
- One tool, several steps: if a tool's clause names several steps and
  no other tool is in the sentence, use is all of them joined with "|"
  (rule `same_clause:all_uses`), e.g. Covidence
  "reference_management|screening".
- A heading that names two stages is skipped when `use_heading_first`;
  if nothing else decides, the use is `unassigned` (conflict).

## Checking by several people and q markers

Dimension `checking` (Independent, Checked, Discussed, Third person,
Agreement statistic) and `q_markers` (Themes emerged, Inductive, Going
beyond, Reflexivity). A checking hit gets its stage (selection /
analysis) as its `use`, from its own word list (`use_vocabularies:
{checking: checking_stages}`), with the heading before the sentences
around it (`use_heading_first`). `named` (other items in the sentence)
is per dimension, so checking hits do not change tool uses; the "other
tool in the sentence" rule (other_tools) applies to tool_uses only, and
a tool that any condition of its own entry rules out (unless, sections,
not_sections, parts, near; `pattern_if_listed` counts as for its own
row) does not count as another tool: `entry_applies` decides both.
`in_scope` (sections, not_sections, parts, not_parts) is shared with
citations.citation_rows, so a row by citation follows the same
conditions as a row by name. Items matched by item and use are judged once (no strict
column).

Authors' contributions are read for checking only: profile
`dimension_sections: {checking: <section title pattern>}` keeps a
dimension's hits in those sections whatever the part (keep_parts /
kept_indices); xml_text reads `<fn fn-type="con">` (front or back, in
any fn-group, text in paragraphs or not) as back_matter section "Author
contributions", and a `<notes>` / `<app>` with its own title as a
section of that title. Other checking / q items stay draft.
check_analysis_checked and q_reflexivity have `person_decides: true` in
tests/profiles/items_ts.yaml: whatever their accuracy, a person decides them (named in
the notes of make_map, marked in item_accuracy.csv and the viewer).

## Citations

`src/citations.py` finds citations through the reference list
(numbered references are supported too, so that citations are found in
every style; author-year citations are mostly found by the name
patterns, e.g. "Thomas and Harden, 2008").

- Numbered (Vancouver) papers: rebuilds the numbered reference list
  (numbers 1, 2, 3 ... in order; the next number may be glued to the
  end of the entry before it in a PDF; one label the reader lost is
  skipped, so the entries after it are kept and the lost entry stays in
  the one before), finds the entry that matches a citation item's
  `reference_pattern`, and adds a row (rule `numbered_reference:N`) for
  each sentence that cites N as "[N]" or as a superscript glued to the
  text ("synthesis,30") or after "ref." / "refs." ("based on refs.
  12–14"). Not decimals ("0.82"), not page numbers ("p75"), not a number
  glued to Table, Fig, Stage, Phase or Step in any of three cases
  ("Table1", "TABLE1", "table1"). A sentence that already has a row for
  the item by name gets none by number; a sentence written twice
  (abstract and Methods) is told apart by the sentences around it. In
  XML without reference labels, references are numbered by their place
  in the list when the in-text citations are numbers.
- Author-year (APA, Harvard) papers in XML: the citation's `<xref rid>`
  points to the `<ref id>`; if that entry matches `reference_pattern`, a
  row is added (rule `xml_reference:ID`), which finds citations written
  differently from the name pattern. xml_text marks each citation's
  place while building the text (private-use characters, removed
  after), so it goes to the sentence it stands in.
- Author-year PDFs: only the name patterns, unless
  `pdf_reading.link_citations` is on (links to the reference list; rule
  `pdf_link:...`, see pdf.md).
