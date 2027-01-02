# Decisions on scope

What the tool counts. Rules that put these
decisions into code are in [matching.md](matching.md).

The profiles for qualitative evidence syntheses (thematic synthesis,
GRADE-CERQual) are on hold: their items wait for the view of qualitative
methodologists. The decisions about them below describe the profiles as
they are.

- The stages of the method are items of their own (dimension `stages`), not
  only labels on tool hits. Set with `stages_as_items: true` in the profile.
  A heading that names a stage ("Stage 1: line-by-line coding") also counts.
- The stages are also counted strictly, in Thomas & Harden's own words
  (dimension `stage_terms`, items `stage_1_term` to `stage_3_term`):
  "line-by-line coding" (hyphens or spaces) or "coded line by line"
  with nothing between, "descriptive theme(s)", "analytical theme(s)",
  in the Methods. Other wording ("free codes", "analytic themes",
  "coded the data line by line") counts for the broad stage items only,
  so the strict items are a subset of them and the two maps can be put
  side by side (how often a paper names the stages in the original
  words, against how often it describes them at all). A general
  description of the method with these words counts too: the items
  measure the wording, not what was done.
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
- Vague tool reports: keep apart "the paper does not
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
    same clause ("used to manage data and support thematic analysis"),
    the step counts (rule `same_clause:after_generic`), but only if no
    other tool is named in the sentence. A step only in another clause of
    the sentence does not count ("After screening, NVivo was used to
    manage data"): the use then comes from the heading or nearby
    sentences, else it is `unspecified`. A tie between a generic word and one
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
  Exception: checking by several people is
  also read in the authors' contributions (`dimension_sections`).
- Supplementary files: an item
  reported only in a supplement, a figure or a table image (e.g. a
  PRISMA checklist given as a file, with no PRISMA in the text) is
  reported = no (outside_methods = yes in the reference standard), as
  for other text outside the Methods. The batch can search supplements
  (`--supplements`) and flag such items for a person; the flag is not
  part of the judgement. Exception: a PRISMA checklist or PRISMA flow diagram given as a
  supplementary file counts as PRISMA reported (items_ts.yaml
  `supplements: true` on guideline_prisma), and an
  ENTREQ checklist given as a file counts as ENTREQ (guideline_entreq). Only the checklist or diagram itself counts (profile
  `supplement_pattern`), not a mention. Reason:
  in 2010-2015 several papers gave the checklist without naming PRISMA
  in the text, so a text-only count makes the rise of PRISMA over time
  look larger than it was. Reference values made before this rule
  do not have it (re-check PRISMA rows with supplements).
- What was synthesised: dimension
  `synthesised_data` in the profile, three yes/no items in items_ts.yaml
  that encode the agreed five categories (all findings text; quotes
  only; interpretations only; both; not stated). Annotated from the
  2021-2025 sample on.
- Figures cited from the Methods (in scope for the
  reference standard). The tool keeps hits in figures cited by kept
  sentences (`include_cited_floats: [figure]`); tables are not kept,
  because tables cited from Methods often list the included studies.

## Target trial emulation profile (draft)

For the second profile
(`config/profiles/target_trial_emulation.yaml`, items in
`annotation/items_tte.yaml`, rule book `docs/rulebook_tte.md`):

- Papers: original studies that call themselves an emulation of a
  target trial.
- Objective items only, based on the components of a target trial
  protocol and the TARGET reporting guideline: the protocol given as a
  table, eight protocol components (eligibility, treatment strategies,
  assignment, start and end of follow-up, outcomes, causal contrast,
  statistical analysis), time zero aligned with eligibility and
  assignment, a method for confounding (one grouped item), sensitivity
  analysis, E-value and negative control (three items), data source, registration, code
  or data availability, a reporting guideline, software. "Labelled as
  target trial emulation" is not an item: it is the inclusion
  criterion.
- The Methods only. Whether the Results follow the protocol is not
  checked.
- Tables cited from the Methods are read (`include_cited_floats:
  [figure, table]`): the protocol is often given as a table, and a
  component given only there counts as reported. A Methods sentence
  that points to the protocol table makes the protocol-table item
  found; a supplementary table counts too.
- Code and data availability are also read in their own sections
  ("Data availability statement"; `dimension_sections`). A statement
  that data or code are not shared counts: the item is whether
  availability is stated, so the negation is not checked
  (`ignore_negation`).

The word lists were written on papers set apart for tuning; they have
not been evaluated.

The TTE profile is on hold: it
stays in the repository as a draft, and its evaluation waits.

## Transparency profile (draft)

For a profile used to compare
MethodTrace with another rule-based tool on a blind sample
(`config/profiles/transparency.yaml`, items in
`annotation/items_transparency.yaml`, rule book
`docs/rulebook_transparency.md`):

- Six items about the paper's own study: a competing-interests
  statement (a denial counts), funding received (a statement of no
  funding does not count; support from the authors' own institution, or
  from the authors themselves, does), registration (also the registry id of the trial a secondary
  analysis uses), data shared (a repository or accession, a supplement,
  or a statement that the data are in the article; "on request" does
  not count, nor do data that are "available", or promised for later, with no place named, nor do access after an approval without a deposit and the data of others, such as a
  public database), code shared (not "on request", not naming the software
  used), a reporting guideline followed.
- The whole paper is read except the title, keywords, references and
  floats (`include_parts`), since these statements are mostly in the
  back matter and the front-matter notes. Figure captions are read for
  the reporting guideline only (`dimension_sections`).
- A diagram named after a guideline ("CONSORT flow diagram",
  "PRISMA diagram", "PRISMA flowchart") counts as following the guideline, also when it
  is only in a figure caption.
- English only: the word lists are not translated, so a statement in
  another language is missed. The development and evaluation samples
  hold English-language papers only, chosen by the language the article
  declares (`xml:lang` on `<article>`), so a bilingual paper counts by
  that language.
- The word lists are our own, written from these definitions on a
  development sample; no pattern is taken from another tool.

The word lists have not been evaluated.

## GRADE-CERQual profile (draft, on hold)

How a qualitative evidence synthesis reports its GRADE-CERQual
assessments (`config/profiles/cerqual.yaml`, items in
`annotation/items_cerqual.yaml`, rule book `docs/rulebook_cerqual.md`).
The items follow the reporting questions of Wainwright et al. 2023
(Health Research Policy and Systems 21:77); the item texts and word
lists are our own.

- Most items ask whether the paper uses the exact words of the guidance
  (Lewin et al. 2015; Implementation Science series 2018): the full
  name "GRADE-CERQual", "confidence", the component names, the levels
  of concern ("no or very minor", "minor", "moderate", "serious"
  concerns) and of confidence ("high", "moderate", "low", "very low"),
  the table names "Summary of Qualitative Findings" and "Evidence
  Profile". Other wording ("major concerns", "methodological quality",
  "summary of findings table") is not counted; some of it is written as
  rows with no item, for a person to read.
- A level counts also at the end of a list ("minor, moderate or serious
  concerns"), and also in a negative sentence: the profile has no
  negation (`negation_pattern: '(?!)'`), since the items are about the
  words used.
- A component name counts only near the approach (CERQual, "component",
  "domain", "confidence", one of the tables or another component in the
  sentence, the sentences around it or the heading): "relevance" and
  "coherence" are common words.
- The whole paper is read except the references; tables count, since
  the assessments are mostly in the Summary of Qualitative Findings and
  the Evidence Profile. With `--supplements`, the levels and the table
  names count in a supplementary file too (`supplements: true`).
- The guidance is cited through the reference list
  (`reference_pattern`) or by first author and year when the reference
  list has the work (`pattern_if_listed`).
- Two items are signals for a person (`person_decides`): CERQual named
  in a section on the quality appraisal of studies, and coherence
  described as consistency within or across studies.
