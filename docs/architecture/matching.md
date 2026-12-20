# Matching

From sentences to hits: `src/paper.py`, `src/profile_options.py`,
`src/matcher.py`, `src/citations.py` and `src/phrases.py`. The
decisions behind these rules are in [scope.md](scope.md).

- `src/matcher.py`: searches a list of sentences and writes a CSV. One row per
  sentence and item; if an item matches twice in a sentence, the matches are
  joined with "; ". If the matches point to different stages (or uses), the
  row is `unassigned` with rule `multiple_matches:conflict`; its
  `use_candidates` include the uses of the other matches (December 2026).
  `reference_pattern` and `pattern_if_listed` follow the item's
  `case_sensitive`, like its `pattern`. Stage items come
  from the `stages` list in the profile. `assign_use` gives tools their use.
  `keep_parts` filters rows by part.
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
- `src/phrases.py` (`methodtrace phrase`): phrases as a simpler way to
  write patterns (decision by the user, December 2026: in the profile
  itself, not in a separate file). Keys: `phrases` (dimension entries,
  with or instead of `pattern`; stages, with exact_patterns; tool_uses
  and every list named in use_vocabularies, such as checking_stages,
  with patterns: profile_options.use_vocabularies), `unless_phrases`, `near_phrases`.
  An empty list is refused (it would match every sentence).
  matcher.load_profile turns them into patterns (`expand_phrases`) and
  removes the phrase keys, so the matcher is unchanged; a profile
  without phrases is read exactly as before. One phrase may be given
  as text instead of a list; anything else that is not a list of text
  is refused. Syntax: space = spaces or
  hyphens, `word*` any ending, `a/b` any one, `[word]` optional, `...`
  up to 5 words in the sentence (`...N`, only between two words that
  must be there; a skipped word holds no hyphen or dash, so
  "well-known" is two words: a word that could hold one backtracked
  exponentially on a run of hyphens, December 2026), word edges at
  both ends.
  Rewriting an existing regex as phrases is a rule change: test it on
  the check sets like any other. The rule book shows phrases as written
  with their pattern.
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
  of the entry before it in a PDF; one label the reader lost is skipped,
  so the entries after it are kept and the lost entry stays in the one
  before: review 8, December 2026), finds the entry that matches a
  citation item's `reference_pattern`, and adds a row (rule
  `numbered_reference:N`) for each sentence that cites N as "[N]" or as a
  superscript glued to the text ("synthesis,30") or after "ref." /
  "refs." ("based on refs. 12–14"). Not decimals ("0.82"),
  not page numbers ("p75"), not a number glued to Table, Fig, Stage,
  Phase or Step in any of three cases ("Table1", "TABLE1", "table1").
  A sentence that already has a row for the item by name gets none by
  number; a sentence written twice (abstract and Methods) is told apart
  by the sentences around it. In XML without reference labels, references
  are numbered by their place in the list when the in-text citations are
  numbers. Author-year (APA, Harvard) papers in XML (v0.39): the
  citation's `<xref rid>` points to the `<ref id>`; if that entry matches
  `reference_pattern`, a row is added (rule `xml_reference:ID`), which
  finds citations written differently from the name pattern. xml_text
  marks each citation's place while building the text (private-use
  characters, removed after), so it goes to the sentence it stands in. Author-year
  PDFs: only the name patterns, unless `pdf_reading.link_citations` is on
  (links to the reference list; rule `pdf_link:...`, see pdf.md).
- Checking by several people and q markers (0.1.0; decision by the user
  to promote these drafts): dimension `checking` (Independent, Checked,
  Discussed, Third person, Agreement statistic) and `q_markers` (Themes
  emerged, Inductive, Going beyond, Reflexivity). A checking hit gets its stage (selection / analysis) as
  its `use`, from its own word list (`use_vocabularies: {checking:
  checking_stages}`), with the heading before the sentences around it
  (`use_heading_first`). `named` (other items in the sentence) is now
  per dimension, so checking hits do not change tool uses; the "other
  tool in the sentence" rule (other_tools) applies to tool_uses only,
  and a tool that its own unless or near rules out does not count as
  another tool (review 8, December 2026; no change on the check sets). Items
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
  keeps EndNote. The text before a break reaches back to the last
  break kept, so a list break before it does not hide a clause break
  ("titles and abstracts independently and excluded those that did not
  meet"; December 2026, code review). After a break with a comma the
  text after runs on over a bare " and " to the next break with a comma,
  so "not searched, and NVivo and EndNote were used" keeps NVivo too;
  a bare " and " still looks only to the next break (code review 9).
  `sections: PATTERN` on an entry: it is tried only in sentences of a
  section whose title matches, and not on the heading line itself
  (transparency profile: the text of a "Funding" section, often a
  funder and an award number alone, counts unless it says there was no
  funding). `not_sections: PATTERN`: never in such a section (grants
  named under "Competing interests" are not the study's funding). Both
  December 2026; the rule book shows them. `parts: [PART, ...]` and
  `not_parts: [PART, ...]` on an entry (review 10, December 2026):
  only in, or never in, these parts of the paper; a sentence of no
  known part is kept; part names are checked when the profile is
  loaded (profile_options.PART_NAMES). Transparency: "Funded by" is
  not counted in the introduction or discussion (other studies'
  funding), while "Study funded by" ("This work was supported by")
  counts in every part.
  `ignore_negation: true` on an entry turns the check off where the
  negation is part of the item (TTE availability: "data are not
  publicly available" is a statement of availability). Separate from clause_delimiters, so uses do not change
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
- Patterns are compiled once (`rx` is cached), for batch runs.
