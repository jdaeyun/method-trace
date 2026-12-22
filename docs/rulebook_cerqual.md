# Rule book: GRADE-CERQual reporting (whole paper)

Profile version 0.1.0.dev0, items version 0.1.0.dev0. Made with `methodtrace rulebook` from `cerqual.yaml` and `items_cerqual.yaml`; do not edit by hand (change the profile or the items and make it again).

How to read it: for each item, *Reported if* and *Not if* are the definition a person uses; *What the tool counts* is the rule the tool follows. Patterns are regular expressions, split into their alternatives: `\b` is a word edge, `\s+` one or more spaces, `\w*` any letters, `(a|b)` a or b, `?` optional, `[^.;]{0,60}?` up to 60 characters within the sentence. Phrases (`phrases:` in the profile, see `methodtrace phrase --help`) are shown as written, with the pattern they become. A row is counted only in the parts of the paper listed in `include_parts`, in no cited figures or tables (`include_cited_floats` is empty) and, for the dimensions in `dimension_sections`, in those sections (see General rules). The tool also writes rows for any profile entries that no active item uses (such as entries kept for draft or retired items); the paper x item table counts active items only.

## Naming the approach

### CERQual named

Id `cerq_named`; status active.

**Reported if:** The paper names the approach in any form (CERQual, GRADE-CERQual, GRADE CERQual).

**Not if:** Only its full name in words with no abbreviation; only the reference list.

**What the tool counts** (dimension `naming`, item `CERQual named`):

Entry: "CERQual", "GRADE-CERQual", "GRADE CERQual", "GRADECERQual"

- Matches (case ignored):
  - Any of:
    - `(?<![a-z])CERQual\b`
    - `\bGRADECERQual\b`
- Negation: none in this profile (`negation_pattern` never matches).

### Full name of the approach

Id `cerq_full_name`; status active.

**Reported if:** The paper writes "GRADE-CERQual" (with a hyphen, a space or neither) at least once.

**Not if:** Only "CERQual".

**What the tool counts** (dimension `naming`, item `GRADE-CERQual named`):

Entry: The full name of the approach since 2018

- Matches (case ignored):
  - `\bGRADE[\s\-‐‑–—]*CERQual\b`
- Negation: none in this profile (`negation_pattern` never matches).

### CERQual in the title, abstract or keywords

Id `cerq_title_abstract`; status active.

**Reported if:** CERQual (in any form) is in the title, the abstract or the keywords.

**Not if:** Only in the body of the paper.

**What the tool counts** (dimension `naming`, item `CERQual named`, only in the parts `title`, `abstract`, `keywords`):

Entry: "CERQual", "GRADE-CERQual", "GRADE CERQual", "GRADECERQual"

- Matches (case ignored):
  - Any of:
    - `(?<![a-z])CERQual\b`
    - `\bGRADECERQual\b`
- Negation: none in this profile (`negation_pattern` never matches).

## Guidance cited

### Cites the 2018 guidance

Id `cerq_cites_2018`; status active.

**Reported if:** The paper cites at least one paper of the Implementation Science series "Applying GRADE-CERQual to qualitative evidence synthesis findings" (2018).

**Not if:** Only other CERQual papers (2015, reviews that used it, translations).

**What the tool counts** (dimension `guidance`, item `Implementation Science series (2018)`):

Entry:

- Matches (case ignored):
  - `(?!)`
- Also, only if the reference list has the work:
  - `\b(Lewin|Munthe[\s\-‐‑–—]*Kaas|Colvin|Glenton|Noyes|Booth)(\s*(\(\s*)?(et\s+al\.?\s*)?|(\s*,\s*[\w\-‐‑]+){1,2}\s*,?\s*et\s+al\.?\s*),?\s*\(?2018[a-z]?\b` (also with one or two co-authors before "et al." ("Lewin, Bohren, et al., 2018"))
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bApplying\s+GRADE[\s\-‐‑–—]*CERQual\s+to\s+qualitative\s+evidence\s+synthesis\s+findings`
- Negation: none in this profile (`negation_pattern` never matches).

### Cites the 2015 guidance

Id `cerq_cites_2015`; status active.

**Reported if:** The paper cites Lewin et al. 2015, "Using qualitative evidence in decision making for health and social interventions" (PLOS Medicine).

**Not if:** Only other CERQual papers.

**What the tool counts** (dimension `guidance`, item `Lewin et al. 2015`):

Entry:

- Matches (case ignored):
  - `(?!)`
- Also, only if the reference list has the work:
  - `\bLewin\s*(\(\s*)?(et\s+al\.?\s*)?,?\s*\(?2015[a-z]?\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bUsing\s+qualitative\s+evidence\s+in\s+decision\s+making\s+for\s+health\s+and\s+social\s+interventions`
- Negation: none in this profile (`negation_pattern` never matches).

## Words of the approach

### "Confidence" used for the approach

Id `cerq_confidence_word`; status active.

**Reported if:** The paper speaks of confidence in the (review) findings, or uses "confidence" in a sentence that names CERQual.

**Not if:** "Confidence" only as part of the name written out ("Confidence in the Evidence from Reviews of Qualitative research"); confidence intervals.

**What the tool counts** (dimension `words`, item `Confidence used`):

Entry 1 of 2: "confidence in the (review) findings", or "confidence" in a sentence that names CERQual; not the words of its name ("Confidence in the Evidence from Reviews of Qualitative research")

- Matches (case ignored):
  - `\bconfidence\s+in\s+(the\s+|each\s+|these\s+|our\s+|all\s+)?(individual\s+)?(review\s+|synthesis\s+|synthesi[sz]ed\s+|qualitative\s+)?(findings?|evidence\s+from\s+the\s+review)\b(?!\s+(of|from)\s+reviews\s+of\s+qualitative)`
- Negation: none in this profile (`negation_pattern` never matches).

Entry 2 of 2: the same item, by a second rule

- Matches (case ignored):
  - Any of:
    - `\bconfidence\b(?!\s+in\s+the\s+evidence\s+from\s+reviews)(?=[^.;]*CERQual)`
    - `CERQual\b[^.;]*\bconfidence\b(?!\s+in\s+the\s+evidence\s+from\s+reviews)`
- Negation: none in this profile (`negation_pattern` never matches).

### Quality, certainty or strength with CERQual

Id `cerq_other_word`; status active; a person decides (never counted automatically).

**Reported if:** A sentence that names CERQual speaks of the quality, certainty, strength, trustworthiness or credibility of the evidence or findings.

**Not if:** These words only about the included studies, away from CERQual.

**What the tool counts** (dimension `words`, item `Other word with CERQual`):

Entry: quality / certainty / strength of the evidence or findings, in a sentence that names CERQual (for a person to read)

- Matches (case ignored):
  - Any of:
    - `\b(quality|certainty|strength|trustworthiness|credibility)\s+of\s+(the\s+)?(qualitative\s+|review\s+|synthesis\s+)?(evidence|findings?)\b(?=[^.;]*CERQual)`
    - `CERQual\b[^.;]*\b(quality|certainty|strength|trustworthiness|credibility)\s+of\s+(the\s+)?(qualitative\s+|review\s+|synthesis\s+)?(evidence|findings?)\b`
- Negation: none in this profile (`negation_pattern` never matches).

## The four components (exact names)

### "Methodological limitations" (component)

Id `cerq_comp_methodological_limitations`; status active.

**Reported if:** The component is named "methodological limitations".

**Not if:** "Methodological quality" or other names; methodological limitations of the review itself, away from the approach.

**What the tool counts** (dimension `components`, item `Methodological limitations`):

Entry:

- Matches (case ignored):
  - `\bmethodological\s+limitations?\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `CERQual\b`
    - `\bcomponents?\b`
    - `\bdomains?\b`
    - `\bconfidence\b`
    - `\bsummar(y|ies)\s+of\s+qualitative\s+findings\b`
    - `\bevidence\s+profiles?\b`
    - `\bcoherence\b`
    - `\badequacy\b`
    - `\brelevance\b`
- Negation: none in this profile (`negation_pattern` never matches).

### "Coherence" (component)

Id `cerq_comp_coherence`; status active.

**Reported if:** The component is named "coherence".

**Not if:** "Cohesion", "consistency" or other names; coherence of the themes, away from the approach.

**What the tool counts** (dimension `components`, item `Coherence`):

Entry:

- Matches (case ignored):
  - `\bcoherence\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `CERQual\b`
    - `\bcomponents?\b`
    - `\bdomains?\b`
    - `\bconfidence\b`
    - `\bsummar(y|ies)\s+of\s+qualitative\s+findings\b`
    - `\bevidence\s+profiles?\b`
    - `\bmethodological\s+limitations?\b`
    - `\badequacy\b`
    - `\brelevance\b`
- Negation: none in this profile (`negation_pattern` never matches).

### "Adequacy" (component)

Id `cerq_comp_adequacy`; status active.

**Reported if:** The component is named "adequacy" or "adequacy of data".

**Not if:** "Richness", "quantity of data" or other names; adequacy of the search or of other things, away from the approach.

**What the tool counts** (dimension `components`, item `Adequacy`):

Entry: "adequacy" or "adequacy of (the) data"

- Matches (case ignored):
  - `\badequacy\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `CERQual\b`
    - `\bcomponents?\b`
    - `\bdomains?\b`
    - `\bconfidence\b`
    - `\bsummar(y|ies)\s+of\s+qualitative\s+findings\b`
    - `\bevidence\s+profiles?\b`
    - `\bmethodological\s+limitations?\b`
    - `\bcoherence\b`
    - `\brelevance\b`
- Negation: none in this profile (`negation_pattern` never matches).

### "Relevance" (component)

Id `cerq_comp_relevance`; status active.

**Reported if:** The component is named "relevance".

**Not if:** "Applicability" or other names; relevance of the studies to the question, away from the approach.

**What the tool counts** (dimension `components`, item `Relevance`):

Entry:

- Matches (case ignored):
  - `\brelevance\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `CERQual\b`
    - `\bcomponents?\b`
    - `\bdomains?\b`
    - `\bconfidence\b`
    - `\bsummar(y|ies)\s+of\s+qualitative\s+findings\b`
    - `\bevidence\s+profiles?\b`
    - `\bmethodological\s+limitations?\b`
    - `\bcoherence\b`
    - `\badequacy\b`
- Negation: none in this profile (`negation_pattern` never matches).

## Levels of concern (exact words)

### "No or very minor concerns"

Id `cerq_concern_none`; status active.

**Reported if:** The level is written "no or very minor concerns" (also at the head of a list of levels ending in "concerns").

**Not if:** "No concerns", "very minor concerns" alone, "low concerns".

**What the tool counts** (dimension `concern_levels`, item `No or very minor concerns`):

Entry:

- Matches (case ignored):
  - `\bno\s+or\s+very\s+minor(?=((\s*,\s*|\s+)(or\s+|and\s+|to\s+)?(minor|moderate|serious))*\s+concerns?\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

### "Minor concerns"

Id `cerq_concern_minor`; status active.

**Reported if:** The level is written "minor concerns" (also in a list of levels ending in "concerns").

**Not if:** The "very minor" of "no or very minor concerns".

**What the tool counts** (dimension `concern_levels`, item `Minor concerns`):

Entry:

- Matches (case ignored):
  - `(?<!very\s)\bminor(?=((\s*,\s*|\s+)(or\s+|and\s+|to\s+)?(no\s+or\s+very\s+minor|moderate|serious))*\s+concerns?\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

### "Moderate concerns"

Id `cerq_concern_moderate`; status active.

**Reported if:** The level is written "moderate concerns" (also in a list of levels ending in "concerns").

**Not if:** "Medium concerns" or other names.

**What the tool counts** (dimension `concern_levels`, item `Moderate concerns`):

Entry:

- Matches (case ignored):
  - `\bmoderate(?=((\s*,\s*|\s+)(or\s+|and\s+|to\s+)?(no\s+or\s+very\s+minor|minor|serious))*\s+concerns?\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

### "Serious concerns"

Id `cerq_concern_serious`; status active.

**Reported if:** The level is written "serious concerns" (also in a list of levels ending in "concerns").

**Not if:** "Major", "substantial" or "significant" concerns.

**What the tool counts** (dimension `concern_levels`, item `Serious concerns`):

Entry:

- Matches (case ignored):
  - `\bserious(?=((\s*,\s*|\s+)(or\s+|and\s+|to\s+)?(no\s+or\s+very\s+minor|minor|moderate))*\s+concerns?\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

## Levels of confidence (exact words)

### "High confidence"

Id `cerq_confidence_high`; status active.

**Reported if:** The level is written "high confidence" (also in a list of levels ending in "confidence").

**Not if:** "High certainty", "high quality".

**What the tool counts** (dimension `confidence_levels`, item `High confidence`):

Entry:

- Matches (case ignored):
  - `\bhigh(?=((\s*,\s*|\s+)(or\s+|and\s+|to\s+)?(moderate|low|very\s+low))*\s+confidence\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

### "Moderate confidence"

Id `cerq_confidence_moderate`; status active.

**Reported if:** The level is written "moderate confidence" (also in a list of levels ending in "confidence").

**Not if:** "Medium confidence", "moderate certainty".

**What the tool counts** (dimension `confidence_levels`, item `Moderate confidence`):

Entry:

- Matches (case ignored):
  - `\bmoderate(?=((\s*,\s*|\s+)(or\s+|and\s+|to\s+)?(high|low|very\s+low))*\s+confidence\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

### "Low confidence"

Id `cerq_confidence_low`; status active.

**Reported if:** The level is written "low confidence" (also in a list of levels ending in "confidence").

**Not if:** The "low" of "very low confidence".

**What the tool counts** (dimension `confidence_levels`, item `Low confidence`):

Entry:

- Matches (case ignored):
  - `(?<!very\s)\blow(?=((\s*,\s*|\s+)(or\s+|and\s+|to\s+)?(high|moderate|very\s+low))*\s+confidence\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

### "Very low confidence"

Id `cerq_confidence_very_low`; status active.

**Reported if:** The level is written "very low confidence" (also in a list of levels ending in "confidence").

**Not if:** "Very low certainty".

**What the tool counts** (dimension `confidence_levels`, item `Very low confidence`):

Entry:

- Matches (case ignored):
  - `\bvery\s+low(?=((\s*,\s*|\s+)(or\s+|and\s+|to\s+)?(high|moderate|low))*\s+confidence\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

## The two tables (exact names)

### "Summary of Qualitative Findings" named

Id `cerq_soqf_name`; status active.

**Reported if:** The paper names a "Summary of Qualitative Findings" table (or SoQF), in the text, a caption or a supplementary file.

**Not if:** "Summary of findings table" without "qualitative" (a flag for a person); a table with these contents under another name.

**What the tool counts** (dimension `tables`, item `Summary of Qualitative Findings`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bsummar(y|ies)\s+of\s+qualitative\s+findings?\b`
    - `\bSoQFs?\b`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

### "Evidence Profile" named

Id `cerq_ep_name`; status active.

**Reported if:** The paper names an "Evidence Profile" (table), in the text, a caption or a supplementary file.

**Not if:** A table with these contents under another name.

**What the tool counts** (dimension `tables`, item `Evidence Profile`):

Entry:

- Matches (case ignored):
  - `\bevidence\s+profiles?\b`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - `\w`
- Negation: none in this profile (`negation_pattern` never matches).

## Signals for a person

### CERQual under quality appraisal

Id `cerq_in_appraisal_section`; status active; a person decides (never counted automatically).

**Reported if:** CERQual is named in a section about the quality appraisal of the included studies (a sign it may have been used to appraise studies).

**Not if:** A section about confidence in the findings, also when it follows the appraisal.

**What the tool counts** (dimension `fidelity_signals`, item `CERQual in a quality appraisal section`):

Entry:

- Matches (case ignored):
  - Any of:
    - `(?<![a-z])CERQual\b`
    - `\bGRADECERQual\b`
- Only in a section whose title has (not its heading line):
  - Any of:
    - `\b(quality|critical|methodological)\s+(appraisal|assessment)\b`
    - `\brisk\s+of\s+bias\b`
    - `\bappraisal\b`
- Never in a section whose title has:
  - Any of:
    - `\bconfidence\b`
    - `CERQual\b`
    - `\bcertainty\b`
- Negation: none in this profile (`negation_pattern` never matches).

### Coherence described as consistency across studies

Id `cerq_coherence_as_consistency`; status active; a person decides (never counted automatically).

**Reported if:** Coherence is described as consistency within or across (or between) the included studies, not as the fit between the data and the review finding.

**Not if:** The fit between the data and the finding, with consistency only as an example.

**What the tool counts** (dimension `fidelity_signals`, item `Coherence as consistency across studies`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bconsisten(t|cy)\s+(with)?in\s+(and|or)\s+(across|between)\s+(the\s+)?(included\s+|primary\s+|individual\s+)?studies\b`
    - `\bconsisten(t|cy)\s+(across|between)\s+(the\s+)?(included\s+|primary\s+|individual\s+)?studies\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - `\bcoherence\b`
- Negation: none in this profile (`negation_pattern` never matches).

## Other dimensions

## General rules

These apply to every item.

### `items`

Value: `items_cerqual.yaml`

### `include_parts`

The whole paper except the references: the assessments are mostly in the Results and in tables (Summary of Qualitative Findings, Evidence Profile), often in a supplementary file.

Value: `title`, `abstract`, `keywords`, `introduction`, `methods`, `results`, `discussion`, `back_matter`, `tables_figures`, `other`, `unknown`

### `scope_rules`

- `lookback_sentences`: `1`
- `lookahead_sentences`: `1`
- `allow_heading_scope`: `True`
- `clause_delimiters`: `;`
- `negation_window`: `5`

### `negation_pattern`

The items are about the words used, not about what was done: a word counts even in a negative sentence ("no or very minor concerns" is itself a level of concern). So no negation.

Value: `(?!)`

### `ordinal_context`

Not used (no stages or tool uses), but read by the matcher

Value: `(?!)`
