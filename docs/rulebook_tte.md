# Rule book: Target trial emulation (Methods reporting)

Profile version 0.2.0.dev0, items version 0.2.0.dev0. Made with `methodtrace rulebook` from `target_trial_emulation.yaml` and `items_tte.yaml`; do not edit by hand (change the profile or the items and make it again).

How to read it: for each item, *Reported if* and *Not if* are the definition a person uses; *What the tool counts* is the rule the tool follows. Patterns are regular expressions, split into their alternatives: `\b` is a word edge, `\s+` one or more spaces, `\w*` any letters, `(a|b)` a or b, `?` optional, `[^.;]{0,60}?` up to 60 characters within the sentence. Phrases (`phrases:` in the profile, see `methodtrace phrase --help`) are shown as written, with the pattern they become. A row is counted only in the parts of the paper listed in `include_parts`, in figures and tables those parts cite (`include_cited_floats`) and, for the dimensions in `dimension_sections`, in those sections (see General rules). The tool also writes rows for profile entries that no active item uses (draft or retired items); the paper x item table counts active items only.

## protocol

### Target trial protocol given as a table

Id `protocol_table`; status active.

**Reported if:** A table cited from the Methods sets out the target trial protocol, or its components next to their emulation ("Specification and emulation of the target trial"). A supplementary table counts when the Methods point to it (decision by the user, December 2026).

**Not if:** A table of baseline characteristics or results of the emulated trial.

**What the tool counts** (dimension `protocol_table`):

Any entry of the dimension (see `protocol_table` under Other dimensions): Protocol table headings, Protocol table cited.

### Eligibility criteria

Id `protocol_eligibility`; status active.

**Reported if:** The Methods (or the protocol table) state who was eligible for the target trial or its emulation (inclusion and exclusion criteria).

**Not if:** Only the selection of the data source, without criteria for individuals.

**What the tool counts** (dimension `protocol`, item `Eligibility criteria`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\beligibility(\s+criteria)?\b`
    - `\binclusion\s+(and\s+exclusion\s+)?criteria\b`
    - `\bexclusion\s+criteria\b`
    - `\beligible\s+(individuals|patients|participants|persons|people|population|for\s+inclusion)\b`
    - `\b(were|was)\s+(considered\s+)?eligible\b`
    - `\bstudy\s+population\s+(included|comprised|consisted)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Treatment strategies

Id `protocol_treatment_strategies`; status active.

**Reported if:** The treatment strategies compared are stated (e.g. initiate drug A versus no initiation, or a dosing strategy).

**Not if:** Only the exposure named, without the strategies being compared.

**What the tool counts** (dimension `protocol`, item `Treatment strategies`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\b(treatment|intervention|therapeutic|dosing|exposure)\s+strateg(y|ies)\b`
    - `\bstrateg(y|ies)\s+(of|to)\s+(initiat\w*|start\w*|continu\w*|discontinu\w*|switch\w*|delay\w*|receiv\w*|us(e|ing))\b`
    - `\b(compared|comparing)\s+(two|the\s+following|three)\s+strategies\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Assignment procedure

Id `protocol_assignment`; status active.

**Reported if:** How individuals were assigned to the strategies is stated (randomised in the target trial; how the emulation assigned them, e.g. by the treatment at baseline, with adjustment for confounding).

**Not if:** Randomised trials named only as background.

**What the tool counts** (dimension `protocol`, item `Assignment procedure`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\btreatment\s+assignment\b`
    - `\bassignment\s+(procedures?|to\s+(the\s+)?(treatment|strateg\w*|arms?|groups?))\b`
    - `\b(were|was)\s+(randomly\s+)?assigned\s+to\s+(the\s+|a\s+|one\s+of\s+the\s+|each\s+|either\s+)?([\w-]+\s+){0,2}(treatment|strateg\w*|arms?|groups?)\b`
    - `\b(emulat\w*|mimic\w*)\s+(the\s+)?(time\s+of\s+)?randomi[sz]ation\b`
    - `\btime\s+of\s+randomi[sz]ation\b`
    - `\brandom(ly)?\s+assign\w*\b`
    - `\b(were|was)\s+randomi[sz]ed\s+to\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Start of follow-up (time zero)

Id `protocol_time_zero`; status active.

**Reported if:** When follow-up starts is stated (time zero, baseline, index date, trial entry).

**What the tool counts** (dimension `protocol`, item `Start of follow-up (time zero)`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\btime[\s-]*(zero|0)\b`
    - `\bstart\s+of\s+(the\s+)?follow[\s-]?up\b`
    - `\bfollow[\s-]?up\s+(started|starts|began|begins|commenced|was\s+started|start(ed)?\s+at)\b`
    - `\b(baseline|index)\s+date\b`
    - `\btrial\s+(entry|baseline)\b`
    - `\bstart\s+of\s+(the\s+)?(trial|study\s+period\s+for\s+each)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### End of follow-up

Id `protocol_end_of_followup`; status active.

**Reported if:** When follow-up ends is stated (the outcome, death, loss to follow-up, a set time or date, whichever came first).

**What the tool counts** (dimension `protocol`, item `End of follow-up`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bend\s+of\s+(the\s+)?follow[\s-]?up\b`
    - `\bfollowed\s+(up\s+)?(from\s+[^.;]{1,80}?\s+)?(until|to|for\s+up\s+to)\b`
    - `\bfollow[\s-]?up\s+(ended|ends|continued|lasted|was\s+(censored|truncated))\b`
    - `\buntil\s+(the\s+)?(earliest|first)\s+of\b`
    - `\badministrative(ly)?\s+censor\w*\b`
    - `\bcensored\s+at\b`
    - `\bmaximum\s+(of\s+)?follow[\s-]?up\b`
    - `\bfollow[\s-]?up\s+(period|time)\s+(was|of)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Outcomes

Id `protocol_outcomes`; status active.

**Reported if:** The outcomes are stated (primary, secondary), with or without their definition.

**What the tool counts** (dimension `protocol`, item `Outcomes`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\b(primary|secondary|main|co-?primary|safety|clinical)\s+(outcomes?|end\s?points?)\b`
    - `\boutcomes?\s+(of\s+interest|measures?|definitions?|(was|were)\s+(defined|ascertained|identified|assessed))\b`
    - `\bend\s?points?\s+(was|were|included)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Causal contrast

Id `protocol_causal_contrast`; status active.

**Reported if:** The causal contrast or estimand is stated (intention-to-treat, per-protocol, or another named effect).

**What the tool counts** (dimension `protocol`, item `Causal contrast`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bintention[\s-]+to[\s-]+treat\b`
    - `\bper[\s-]+protocol\b`
    - `\bcausal\s+contrasts?\b`
    - `\bestimands?\b`
    - `\bas[\s-]treated\b`
    - `\bobservational\s+analog(ue)?\s+of\s+(the\s+)?(intention|per)\b`
    - `\baverage\s+treatment\s+effects?\b`
    - `\btreatment\s+effects?\s+(in|among)\s+the\s+treated\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Statistical analysis

Id `protocol_statistical_analysis`; status active.

**Reported if:** The statistical analysis is described (models, estimates, curves).

**What the tool counts** (dimension `protocol`, item `Statistical analysis`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bstatistical\s+analys[ie]s\b`
    - `\bdata\s+analys[ie]s\b`
    - `\banalytic(al)?\s+(approach|strategy|plan)\b`
    - `\b(Cox|logistic|Poisson|pooled\s+logistic|linear|Fine[\s-]+Gray)\s+((proportional[\s-]+)?hazards?\s+)?(regression|models?)\b`
    - `\bKaplan[\s-]+Meier\b`
    - `\bhazard\s+ratios?\b`
    - `\brisk\s+(differences?|ratios?)\b`
    - `\bcumulative\s+incidence\b`
    - `\bsurvival\s+curves?\b`
    - `\bbootstrap\w*\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## design

### Time zero aligned with eligibility and assignment

Id `time_zero_aligned`; status active.

**Reported if:** The paper says that eligibility, treatment assignment and the start of follow-up were aligned (happen at the same time), or that the design avoids immortal time bias.

**Not if:** Time zero only defined, without saying it is aligned with eligibility and assignment.

**What the tool counts** (dimension `time_zero_alignment`):

Any entry of the dimension (see `time_zero_alignment` under Other dimensions): Time zero aligned, Immortal time bias addressed.

### Method for confounding named

Id `confounding_method`; status active.

**Reported if:** A method used to deal with confounding is named: inverse probability weighting, g-formula or g-estimation, propensity scores, matching, cloning-censoring-weighting, targeted maximum likelihood, standardisation or regression adjustment. One grouped item (decision by the user, December 2026).

**Not if:** Confounding only discussed as a limitation.

**What the tool counts** (dimension `confounding`):

Any entry of the dimension (see `confounding` under Other dimensions): Inverse probability weighting, G-methods (g-formula, g-estimation), Propensity score, Matching, Clone-censor-weight, Targeted maximum likelihood, Standardisation or regression adjustment.

### Sensitivity analysis

Id `sensitivity_analysis`; status active.

**Reported if:** A sensitivity analysis is reported in the Methods.

**What the tool counts** (dimension `sensitivity`, item `Sensitivity analysis`):

Entry:

- Matches (case ignored):
  - `\bsensitivity\s+analys[ie]s\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### E-value

Id `e_value`; status active.

**Reported if:** An E-value is computed for unmeasured confounding.

**What the tool counts** (dimension `sensitivity`, item `E-value`):

Entry:

- Matches (case matters):
  - `\bE[\s-]values?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Negative control

Id `negative_control`; status active.

**Reported if:** A negative control outcome or exposure is used.

**What the tool counts** (dimension `sensitivity`, item `Negative control`):

Entry:

- Matches (case ignored):
  - `\bnegative[\s-]+control(\s+(outcomes?|exposures?))?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## data

### Data source named

Id `data_source`; status active.

**Reported if:** The source of the data is named (a registry, claims or insurance data, electronic health records, a cohort or other database).

**What the tool counts** (dimension `data_source`):

Any entry of the dimension (see `data_source` under Other dimensions): Data source.

## transparency

### Protocol registered or published

Id `registration`; status active.

**Reported if:** The study protocol was registered (e.g. ClinicalTrials.gov, OSF, EU PAS) or published.

**Not if:** Only the trials being emulated were registered.

**What the tool counts** (dimension `registration`):

Any entry of the dimension (see `registration` under Other dimensions): Registered or published protocol.

### Code or data availability

Id `code_or_data_available`; status active.

**Reported if:** The paper says whether its analysis code or data are available, in the Methods or in a data / code availability section (that section is read for this item although it is outside the Methods; decision by the user, December 2026).

**What the tool counts** (dimension `availability`):

Any entry of the dimension (see `availability` under Other dimensions): Code available, Data available.

### Reporting guideline cited

Id `guideline_cited`; status active.

**Reported if:** TARGET, STROBE or RECORD is named or cited as followed.

**What the tool counts** (dimension `guidelines`):

Any entry of the dimension (see `guidelines` under Other dimensions): TARGET, STROBE, RECORD.

### Software named

Id `software_named`; status active.

**Reported if:** The software used for the analysis is named (R, SAS, Stata, SPSS, Python).

**What the tool counts** (dimension `software`):

Any entry of the dimension (see `software` under Other dimensions): R, SAS, Stata, SPSS, Python.

## Tools

A tool row gets its use from the use words (see the items under Tools): the nearest use word wins, in the same clause, then the same sentence, then the sentences around it, then the heading. The names of tools:


## Other dimensions

### `protocol_table`

The protocol given as a table: its caption or its column headings name the target trial and the protocol or its emulation

**Protocol table headings**: The column headings of the protocol table ("Protocol component | Target trial | Emulation")

- Matches (case ignored):
  - Any of:
    - `^\W*(protocol\s+)?(components?|items?|elements?)\s*\|\s*(target[\s-]+trial|hypothetical)`
    - `\|\s*(target[\s-]+trial|hypothetical\s+(target\s+)?trial)[^|]{0,40}\|\s*(\w+\s+)?(emulat|observational)`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Protocol table cited**: A sentence that points to the table of the protocol ("the protocol of the target trial and its emulation are summarised in Table 1", "Supplementary Table S1"). A caption alone is not used: the same words are also Methods headings ("Specification of the target trial").

- Matches (case ignored):
  - Any of:
    - `\b(protocols?|specif\w+|components?|elements?|emulat\w+)\b[^.]{0,120}?\b(e?Tables?|TABLES?)\s*(S|A|e)?\d`
    - `\b(e?Tables?|TABLES?)\s*(S|A|e)?\d+\b[^.]{0,80}?\b(protocols?|specif\w+|components?|elements?|emulat\w+)\b`
- Not counted when the sentence has:
  - `\bbaseline\s+characteristics\b` (a table of baseline characteristics of the emulated trial is not the protocol (items_tte.yaml, not_if))
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\btarget[\s-]+trials?\b`
    - `\bemulat`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `time_zero_alignment`

Time zero aligned with eligibility and treatment assignment (often said as avoiding immortal time bias)

**Time zero aligned**

- Matches (case ignored):
  - Any of:
    - `\balign\w*\b`
    - `\bcoincid\w*\b`
    - `\bsynchroni[sz]\w*\b`
    - `\bat\s+the\s+same\s+time\b`
    - `\bsimultaneous\w*\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\btime[\s-]*(zero|0)\b`
    - `\bstart\s+of\s+(the\s+)?follow[\s-]?up\b`
    - `\beligib\w*\b`
    - `\bassignment\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Immortal time bias addressed**

- Matches (case ignored):
  - `\bimmortal[\s-]+time(\s+bias)?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `confounding`

A method for confounding named: one grouped item (decision by the user, December 2026)

**Inverse probability weighting**

- Matches (case ignored):
  - Any of:
    - `\binverse[\s-]+probability(\s+of\s+(treatment|censoring|exposure)(\s+(and|or)\s+(treatment|censoring|exposure))?)?\s+weight\w*\b`
    - `\bIP[TC]?W\b`
    - `\bstabili[sz]ed\s+weights?\b`
    - `\boverlap\s+weight\w*\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**G-methods (g-formula, g-estimation)**

- Matches (case ignored):
  - `\b(parametric\s+)?g[\s-](formula|computation|estimation|methods?)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Propensity score**

- Matches (case ignored):
  - `\bpropensity[\s-]+scores?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Matching**: "matched" also means "agreed with": not the strategy that matched their data, criteria that matched the trial, or predictive mean matching (an imputation method)

- Matches (case ignored):
  - Any of:
    - `\bmatched\b`
    - `\bmatching\b`
- Not counted when the sentence has:
  - Any of:
    - `\bpredictive\s+mean\s+matching\b`
    - `\b(that|which)\s+(best\s+)?matched\s+(their|the|its)\b`
    - `\b(criteria|strategy|strategies|definitions?)\s+matched\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Clone-censor-weight**

- Matches (case ignored):
  - Any of:
    - `\bclon(e|es|ed|ing)\b`
    - `\bclone[\s-]+censor[\s-]+weight\w*\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Targeted maximum likelihood**

- Matches (case ignored):
  - Any of:
    - `\btargeted\s+(maximum\s+likelihood|minimum\s+loss)(\s+estimation)?\b`
    - `\bTMLE\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Standardisation or regression adjustment**

- Matches (case ignored):
  - Any of:
    - `\bstandardi[sz](ed|ation)\s+(to|over|of\s+the)\b`
    - `\b(adjust(ed|ing|ment)|controll?(ed|ing))\s+for\s+(potential\s+|measured\s+|baseline\s+)?(confound\w*|covariates)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `data_source`

The source of the data named (a registry, claims, records, a cohort)

**Data source**

- Matches (case ignored):
  - Any of:
    - `\bdata\s+(source|sources|were\s+(obtained|drawn|extracted|derived|collected)\s+from|from\s+the)\b`
    - `\bregistr(y|ies)\b`
    - `\bclaims\s+(data|database)\b`
    - `\binsurance\s+(claims|database)\b`
    - `\belectronic\s+(health|medical|patient)\s+records?\b`
    - `\bEHRs?\b`
    - `\bEMRs?\b`
    - `\bdatabases?\b`
    - `\bbiobank\b`
    - `\bcohort\s+study\s+(of|in)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `registration`

Protocol registration or a published protocol

**Registered or published protocol**

- Matches (case ignored):
  - Any of:
    - `\bpre-?registered\b`
    - `\b(study|protocol|analysis|analyses|emulation|plan)\s+(was\s+|were\s+|has\s+been\s+)?(prospectively\s+)?registered\b`
    - `\b(this|our|the\s+present)\s+([\w-]+\s+){0,2}(was|is|has\s+been)\s+(prospectively\s+)?registered\b`
    - `\bregistration\s+(number|no\.?|ID)\b`
    - `\b(published|registered)\s+(study\s+)?protocol\b`
    - `\bprotocol\s+(was\s+|has\s+been\s+)?(published|registered|pre-?registered)\b`
- Not counted when the sentence has:
  - Any of:
    - `\bnot\s+(been\s+)?(pre-?|prospectively\s+)?registered\b`
    - `\btrials?\s+registered\s+(in|at|on)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `availability`

Code or data availability. The item counts a statement either way ("data are not publicly available", "code is not shared"), so the negation is part of the item and not checked

**Code available**

- Matches (case ignored):
  - Any of:
    - `\b((analytic(al)?|statistical|analysis|R|SAS|Stata|computer|source)\s+)?(code|codes|scripts?|syntax)\b[^.;]{0,80}\b(available|GitHub|repository|shared|request|provided|Zenodo|OSF)\b`
    - `github\.com`
- Negation: not checked (the negation is part of the item).

**Data available**

- Matches (case ignored):
  - Any of:
    - `\bdata\s+(are|is|will\s+be|can\s+be|may\s+be)\s+(publicly\s+|openly\s+|freely\s+)?(available|accessible|shared|obtained)\b`
    - `\bdata\b[^.;]{0,60}\b(up)?on\s+(reasonable\s+)?request\b`
    - `\bdata\s+(sharing|availability)\b`
    - `\bdata\b[^.;]{0,40}\b(cannot|can\s+not|could\s+not)\s+be\s+(shared|made\s+available)\b`
    - `\bnot\s+publicly\s+available\b`
    - `\bopen\s+access\s+repository\b`
    - `\bindividual[\s-]level\s+data\s+are\s+not\b`
- Negation: not checked (the negation is part of the item).

### `guidelines`

A reporting guideline cited

**TARGET**

- Matches (case matters):
  - Any of (the acronym in capitals, the words after it in any case ("TARGET Statement", "TARGET guideline")):
    - `\bTARGET\b(?=(?i:[^.;]{0,40}\b(guideline|statement|checklist|reporting|framework)))`
    - `Transparent\s+Reporting\s+of\s+Observational\s+Studies\s+Emulating\s+a\s+Target\s+Trial`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**STROBE**

- Matches (case ignored):
  - phrase `STROBE` = `\bSTROBE\b`
  - phrase `Strengthening the Reporting of Observational Studies in Epidemiology` = `\bStrengthening[\s\-\u2010\u2011\u2013]+the[\s\-\u2010\u2011\u2013]+Reporting[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+Observational[\s\-\u2010\u2011\u2013]+Studies[\s\-\u2010\u2011\u2013]+in[\s\-\u2010\u2011\u2013]+Epidemiology\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**RECORD**

- Matches (case matters):
  - Any of:
    - `\bRECORD(-PE)?\b`
    - `REporting\s+of\s+studies\s+Conducted\s+using\s+Observational\s+Routinely[\s-]collected`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `software`

Software for the analysis named

**R**

- Matches (case matters):
  - Any of:
    - `\bR\s+(version|software|v?\d+\.\d+|statistical|package|Core|Foundation|environment|programming|language|\(R\s+Foundation|\(version)`
    - `\bRStudio\b`
    - `\bR\s*\(v`
    - `\bR,\s+(version\s+)?v?\d+\.\d+`
    - `\bR\s*\(\d+\.\d+\.\d+`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**SAS**

- Matches (case matters):
  - `\bSAS\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Stata**

- Matches (case matters):
  - Any of:
    - `\bStata\b`
    - `\bSTATA\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**SPSS**

- Matches (case matters):
  - `\bSPSS\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Python**

- Matches (case matters):
  - `\bPython\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Other use words

Words that decide no item themselves but change the use of a tool (or the stage of a check).

## General rules

These apply to every item.

### `include_parts`

The Methods only (decision by the user, December 2026)

-: `methods`, `unknown`

### `include_cited_floats`

Tables cited from the Methods are read (decision by the user, December 2026): many papers give the target trial protocol as a table ("Table 1 Specification and emulation of the target trial"), and a component given only there counts as reported.

-: `figure`, `table`

### `dimension_sections`

Code and data availability are mostly stated in their own section after the Discussion: those sections are read for that dimension too.

- `availability`, any of:
  - `^(\d+(\.\d+)*\.?\s*\|?\s*)?\W*((data|code|software|materials?)(\s*(,\s*and|,|and|&|/)\s*(data|code|software|materials?))*\s+(availability|sharing|access)(\s+statement)?|availability\s+of\s+(data|code)((\s*,\s*and|\s*,|\s+and|\s*/)\s*(data|code|materials?))*)\b`

### `scope_rules`

- `lookback_sentences`: `2`
- `lookahead_sentences`: `1`
- `allow_heading_scope`: `True`
- `clause_delimiters`: `;`
- `negation_window`: `5`
- `bracket_isolates_negation` ("We did not adjust for ... (IPW)": a word outside the brackets negates a match inside them too): `False`

### `negation_pattern`

-, any of:
  - `\bnot(?!\s+only\b)\b`
  - `\bno\b`
  - `\bnever\b`
  - `\bwithout\b`
  - `\bneither\b`
  - `\bnor\b`

### `negation_after_needs`

-, any of:
  - `\b(was|were|is|are|be|been|being|did|does|do|had|has|have|could|would|will|should|can|may|might)\s+$`

### `ordinal_context`

Not used (this profile has no stages or tool uses), but read by the matcher

-: `(?!)`
