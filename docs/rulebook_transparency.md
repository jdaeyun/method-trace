# Rule book: Transparency indicators (whole paper)

Profile version 0.10.1.dev0, items version 0.10.1.dev0. Made with `methodtrace rulebook` from `transparency.yaml` and `items_transparency.yaml`; do not edit by hand (change the profile or the items and make it again).

How to read it: for each item, *Reported if* and *Not if* are the definition a person uses; *What the tool counts* is the rule the tool follows. Patterns are regular expressions, split into their alternatives: `\b` is a word edge, `\s+` one or more spaces, `\w*` any letters, `(a|b)` a or b, `?` optional, `[^.;]{0,60}?` up to 60 characters within the sentence. Phrases (`phrases:` in the profile, see `methodtrace phrase --help`) are shown as written, with the pattern they become. A row is counted only in the parts of the paper listed in `include_parts`, in no cited figures or tables (`include_cited_floats` is empty) and, for the dimensions in `dimension_sections`, in those sections (see General rules). The tool also writes rows for any profile entries that no active item uses (such as entries kept for draft or retired items); the paper x item table counts active items only.

## Disclosures

### Competing interests statement

Id `coi`; status active.

**Reported if:** The paper has a statement on competing or conflicting interests, whether interests are declared or denied ("none declared" counts).

**Not if:** No such statement anywhere in the paper.

**What the tool counts** (dimension `coi`):

Any entry of the dimension (see `coi` under Other dimensions): Competing interests statement, Competing interests section.

### Funding received

Id `fund`; status active.

**Reported if:** The paper says who paid for the study (a grant, a funder, a sponsor, a company, the authors' own institution, or the authors themselves, as in "self-funded").

**Not if:** "No specific funding", "unfunded", only the open-access fee was paid ("Open access funding provided by ..."), or no statement.

**What the tool counts** (dimension `funding`):

Any entry of the dimension (see `funding` under Other dimensions): Funded by, Study funded by, Funding acknowledged, Self-funded, Funding section.

## Registration and sharing

### Registration

Id `reg`; status active.

**Reported if:** The paper says its own protocol or study was registered (trial registry id, PROSPERO, OSF registration), or gives the registry id of the trial it analyses.

**Not if:** Only citing a registered trial of others as background.

**What the tool counts** (dimension `registration`):

Any entry of the dimension (see `registration` under Other dimensions): Registry identifier, Registered.

### Data shared

Id `data`; status active.

**Reported if:** The paper tells the reader where the data of this study are, in any part of it (a repository by name, an accession number, a DOI, an address, a website that can be identified, the article or its supplements). Data promised for later count when the deposit is named.

**Not if:** "Publicly available" or "will be made available" with no place named, "on reasonable request", "available from the authors", only after an approval or an application (with no deposit named), only the data of others (a public database, the cited studies), or no statement.

**What the tool counts** (dimension `data_sharing`):

Any entry of the dimension (see `data_sharing` under Other dimensions): Data in a repository or accession, Data in a repository or accession, Accession number, Data in the article or its supplements, Data availability section.

### Code shared

Id `code`; status active.

**Reported if:** The authors' own analysis code is available (a repository or a supplement).

**Not if:** "On request", or only naming the software used.

**What the tool counts** (dimension `code_sharing`):

Any entry of the dimension (see `code_sharing` under Other dimensions): Code available, Code availability section.

## Reporting

### Reporting guideline followed

Id `reporting`; status active.

**Reported if:** The paper says it followed or reported according to a reporting guideline (CONSORT, PRISMA, STROBE, COREQ, ARRIVE, ...).

**Not if:** A guideline only cited or discussed, or used to assess the reporting of other studies.

**What the tool counts** (dimension `reporting_guideline`):

Any entry of the dimension (see `reporting_guideline` under Other dimensions): Reporting guideline followed, Reporting guideline named in full.

## Other dimensions

### `coi`

A statement on competing interests, declared or denied: "none" counts

**Competing interests statement**

- Matches (case ignored):
  - Any of:
    - `\b(competing|conflicts?|conflicting|dualit(y|ies))\s+((financial|commercial|personal|potential|non-?financial)\s+(and\s+non-?financial\s+)?)?(of\s+)?interests?\b`
    - `\b(potential|possible|apparent)\s+conflicts?\b`
    - `\b(financial|commercial|personal)\s+(interests?|relationships?)\b[^.]{0,80}\b(declare|disclose|report|exist|influence)`
    - `\bnothing\s+to\s+(declare|disclose)\b`
    - `\bdeclarations?\s+of\s+interests?\b`
    - `\b(financial\s+)?disclosures?\s*:`
    - `\bdisclosures?\s+(statement|of\s+(potential\s+)?interests?)\b`
    - `\b(no|any)\s+(relevant\s+)?(financial\s+)?disclosures?\b`
    - `\binstitutions?\s+of\s+(one\s+or\s+more\s+of\s+)?the\s+authors?\b[^.]{0,120}\b(has|have)\s+received\b[^.]{0,80}\b(funding|grants?|support|payments?|benefits?)\b`
- Negation: not checked (the negation is part of the item).

**Competing interests section**: the text of a section titled so ("Competing interests: None.")

- Matches (case ignored):
  - `\w`
- Only in a section whose title has (not its heading line):
  - Any of:
    - `\b(competing|conflicts?|conflicting|dualit(y|ies))\s+(of\s+)?interests?\b`
    - `\bCOI\b`
    - `\bdisclosures?\b`
    - `\bdeclarations?\s+of\s+interests?\b`
- Negation: not checked (the negation is part of the item).

### `funding`

Somebody paid for the study: a funder, a grant, the authors' institution, or the authors themselves ("self-funded"). "No funding" is not.

**Funded by**

- Matches (case ignored):
  - Any of:
    - `(?<!self[\s-])\b(funded|sponsored|financed|co-?funded)\s+((in\s+part|partly|partially|financially|generously|jointly|in\s+whole,?\s+or\s+in\s+part,?)\s+)?(by|through|from|under)\b`
    - `\bsupported\s+((in\s+part|partly|partially|financially|generously|jointly)\s+)?(by|through|from|under)\b(?=(?:[^.]|\b\w\.){0,150}\b(grants?|fund\w*|foundation|council|ministry|institutes?|agency|programm?e?s?|fellowships?|awards?|trust|scholarships?|NIH|NSF|NSFC|ERC|NIHR|national|university|department|government|commission|society|charity|projects?|office|DoD|DOE)\b)`
    - `\b(grants?|awards?|fellowships?|scholarships?)\s+(no\.?|number|numbers|nos\.?|#|ID|IDs)\s*[:.]?\s*\w*\d`
    - `\breceived\s+((a|an|the)\s+)?(financial\s+|research\s+)?(support|funding|grants?)\s+from\b`
    - `\bfunding\s+(was\s+|is\s+)?(provided|received|obtained)\s+(by|from)\b`
    - `\bthanks?\s+[^.]{0,80}\bfor\s+(the\s+)?(financial|funding)\s+support\b`
    - `\bfinancial\s+support\s+(of|from)\b`
    - `\bwith\s+the\s+financial\s+support\s+of\b`
    - `\bwith\s+the\s+support\s+of\b(?=(?:[^.]|\b\w\.){0,150}\b(grants?|fund\w*|foundation|council|ministry|institutes?|agency|programm?e?s?|fellowships?|awards?|trust|scholarships?|commission|government)\b)`
    - `\b(supported|funded|sponsored|financed)\s+(this|the|our)\s+(work|study|research|project|trial)\b`
    - `\b(this|the|our)\s+(work|study|research|project|trial)\s+(was|is|has\s+been)\s+((in\s+part|partly|partially|financially|jointly)\s+)?(supported|funded)\s+by\b`
    - `\b(provided|provides|gave)\s+(the\s+)?(financial|funding)\s+support\b`
    - `\bfunding\s+for\s+(this|the)\s+(work|study|research|project|trial)\s+(was|is)\s+(provided|received|obtained)\b`
- Not counted when the sentence has:
  - Any of:
    - `\bno\s+(\w+\s+){0,2}(funds?|funding|funders?|grants?|financial\s+support)\b`
    - `\bnot\s+(\w+\s+){0,3}(funded|supported|received|declared)\b`
    - `\bwithout\s+(any\s+)?(specific\s+|external\s+)?(funding|financial\s+support)\b`
    - `\bunfunded\b`
    - `^(?!.*\b(work|study|research|project|trial)(,\s[^.]{0,60},)?\s+(was|were|is|are|has\s+been)\s+(\w+\s+){0,3}(supported|funded|sponsored|financed)\s+(\w+\s+){0,2}(by|from|through)\b(?!\s+(\w+\s+){0,3}open[\s-]+access)).*\bopen[\s-]+access\s+(funding|publication|fees?)\b`
    - `^(?!.*\b(work|study|research|project|trial)(,\s[^.]{0,60},)?\s+(was|were|is|are|has\s+been)\s+(\w+\s+){0,3}(supported|funded|sponsored|financed)\s+(\w+\s+){0,2}(by|from|through)\b(?!\s+(\w+\s+){0,3}open[\s-]+access)).*\barticle\s+processing\s+charges?\b`
    - `\bwithout\s+the\s+receipt\s+of\b`
    - `\bsupported\s+by\s+(using|the\s+use\s+of)\b`
- Never in a section whose title has:
  - Any of:
    - `\b(competing|conflicts?|conflicting|dualit(y|ies))\b`
    - `\bdisclosures?\b`
    - `\binterests?\b`
- Never in the parts: introduction, results, discussion.
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Study funded by**: the study itself as the subject: counted in every part (a funding statement printed at the end of the discussion)

- Matches (case ignored):
  - Any of:
    - `\b(this|the\s+present|our)\s+(work|study|research|project|trial|review|analysis)\s+(was|is|has\s+been)\s+((in\s+part|partly|partially|financially|jointly)\s+)?(supported|funded|sponsored|financed)\s+((in\s+part|partly|partially|in\s+whole,?\s+or\s+in\s+part,?)\s+)?(by|through|from|under)\b`
    - `\b(financial|research|funding)\s+support\s+for\s+(the|this|our)\s+[^.]{0,60}\b(was|is|were)\s+(provided|supplied|received|obtained|given)\s+(by|from)\b`
    - `(?-i:\b[A-Z]\.\s?(-?[A-Z]\.\s?-?){1,3})\s*(was|is|were|are)\s+((in\s+part|partly|partially|financially)\s+)?(funded|supported)\s+by\b(?=(?:[^.]|\b\w\.){0,150}\b(grants?|funds?|foundation|council|ministry|agency|fellowships?|awards?|trust|scholarships?|NIH|NSF|NSFC|ERC|NIHR|commission|programm?e)\b)`
- Not counted when the sentence has:
  - Any of:
    - `\bno\s+(\w+\s+){0,2}(funds?|funding|funders?|grants?|financial\s+support)\b`
    - `\bnot\s+(\w+\s+){0,3}(funded|supported|received|declared)\b`
    - `^(?!.*\b(work|study|research|project|trial)(,\s[^.]{0,60},)?\s+(was|were|is|are|has\s+been)\s+(\w+\s+){0,3}(supported|funded|sponsored|financed)\s+(\w+\s+){0,2}(by|from|through)\b(?!\s+(\w+\s+){0,3}open[\s-]+access)).*\bopen[\s-]+access\s+(funding|publication|fees?)\b`
    - `\bwithout\s+the\s+receipt\s+of\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Funding acknowledged**: funding thanked for, or a funding label inside a sentence

- Matches (case ignored):
  - Any of:
    - `\b(acknowledges?|acknowledged|acknowledging|grateful|gratitude|thanks?)\b[^.]{0,80}\b(financial\s+support|funding|financing)\s+(from|by|of|under|provided|towards|for|to)\b`
    - `\b(acknowledges?|acknowledged|thanks?|grateful\s+to)\b[^.]{0,120}\bfor\s+(providing\s+)?(the\s+)?(funding|financial\s+support)\b`
    - `\bsupported\s*,\s*in\s+part\s*,\s*by\b`
    - `(?<!\bof\s)\b(funding|grant)(\s*/\s*support|\s+support)?\s*:\s*(?!(none|no|nil|n/?a|not|this|the\s+authors?)\b|\S+@)[A-Z]`
    - `\bsalary\s+(is\s+|was\s+)?supported\s+by\b`
    - `\back?nowledg(e|es|ed|ing)\s+(the\s+)?((generous|financial|funding|research|grant|partial)\s+)*support\s+(from|of|by)\b(?=(?:[^.]|\b\w\.){0,150}\b(grants?|funds?|foundation|council|ministry|agency|fellowships?|awards?|trust|scholarships?|NIH|NSF|NSFC|ERC|NIHR|commission|programm?e)\b)`
    - `\b(acknowledges?|thanks?|grateful\s+to)\b[^.]{0,100}\bfor\s+((a|an|the|his|her|their)\s+)?(?!help|assist|advice|advis|support|comment|discuss|review|writing|manag|prepar|work)([\w-]+\s+(?<!with\s)(?<!on\s)(?<!of\s)(?<!in\s)){0,4}(grants?|fellowships?|scholarships?|studentships?)\b`
    - `\b(acknowledges?|thanks?)\b[^.]{0,200}\bfor\s+funding\b`
    - `\b(acknowledges?|acknowledged|thanks?|grateful\s+to)\b[^.]{0,120}\bfor\s+(providing\s+)?((the|their|its|partial|generous|kind)\s+)+(funding|financial\s+support)\b`
- Not counted when the sentence has:
  - Any of:
    - `\bno\s+(\w+\s+){0,2}(funds?|funding|funders?|grants?|financial\s+support)\b`
    - `\bnot\s+(\w+\s+){0,3}(funded|supported|received|declared)\b`
    - `\bwithout\s+(any\s+)?(specific\s+|external\s+)?(funding|financial\s+support)\b`
    - `\bunfunded\b`
    - `^(?!.*\b(work|study|research|project|trial)(,\s[^.]{0,60},)?\s+(was|were|is|are|has\s+been)\s+(\w+\s+){0,3}(supported|funded|sponsored|financed)\s+(\w+\s+){0,2}(by|from|through)\b(?!\s+(\w+\s+){0,3}open[\s-]+access)).*\bopen[\s-]+access\s+(funding|publication|fees?)\b`
    - `^(?!.*\b(work|study|research|project|trial)(,\s[^.]{0,60},)?\s+(was|were|is|are|has\s+been)\s+(\w+\s+){0,3}(supported|funded|sponsored|financed)\s+(\w+\s+){0,2}(by|from|through)\b(?!\s+(\w+\s+){0,3}open[\s-]+access)).*\barticle\s+processing\s+charges?\b`
    - `\b(?-i:APC)\s+(\w+\s+)?fund\b`
    - `\bwithout\s+the\s+receipt\s+of\b`
- Never in a section whose title has:
  - Any of:
    - `\b(competing|conflicts?|conflicting|dualit(y|ies))\b`
    - `\bdisclosures?\b`
    - `\binterests?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Self-funded**: the authors paid; counted also beside "no external funding" (not a self-funded insurance plan, or participants who paid themselves)

- Matches (case ignored):
  - Any of:
    - `\b(study|research|work|project|trial|review|paper|survey|investigation)\b[^.]{0,40}\b(was|is|has\s+been)\s+(\w+\s+){0,2}self[\s-]?(funded|financed|sponsored)\b(?!\s+(\w+\s+)?(insur\w+|plans?|employers?|patients?|care|students?|treatments?))`
    - `^\W*(funding\W+)?self[\s-]?(funded|financed|sponsored)(?=\W*$|\s+(by|from|through|with)\b)`
    - `\b(a|this|our)\s+(\w+\s+)?self[\s-]?(funded|financed|sponsored)\s+(study|research|project|work|trial|survey)\b`
    - `\b(authors?|investigators?|researchers?)\b[^.]{0,60}\b(own|personal)\s+(funds|funding|money|savings)\b`
    - `\bour\s+(own|personal)\s+(funds|funding|money|savings)\b`
- Never in the parts: introduction, results, discussion.
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Funding section**: the text of a section titled so: the funder and award number alone (money to an author's institution, or an author's employer, is a competing interest, not the study's funding)

- Matches (case ignored):
  - `\w`
- Not counted when the sentence has:
  - Any of:
    - `\binstitutions?\s+of\s+(one\s+or\s+more\s+of\s+)?the\s+authors?\b`
    - `\bauthors?\b[^.]{0,30}\b(is|are|was|were)\s+(an?\s+)?employees?\b`
    - `\bno\s+(\w+\s+){0,2}(funds?|funding|funders?|grants?|support|sources?)\b`
    - `\bnot\s+(\w+\s+){0,3}(funded|supported|received|declared|receive)\b`
    - `\b(none|nil|n/?a|not\s+applicable)\.?\s*$`
    - `^\W*none\b`
    - `\bunfunded\b`
    - `\bwithout\s+(any\s+)?(specific\s+|external\s+)?(funding|financial\s+support)\b`
    - `^(?!.*\b(work|study|research|project|trial)(,\s[^.]{0,60},)?\s+(was|were|is|are|has\s+been)\s+(\w+\s+){0,3}(supported|funded|sponsored|financed)\s+(\w+\s+){0,2}(by|from|through)\b(?!\s+(\w+\s+){0,3}open[\s-]+access)).*\bopen[\s-]+access\s+(funding|publication|fees?)\b`
    - `^(?!.*\b(work|study|research|project|trial)(,\s[^.]{0,60},)?\s+(was|were|is|are|has\s+been)\s+(\w+\s+){0,3}(supported|funded|sponsored|financed)\s+(\w+\s+){0,2}(by|from|through)\b(?!\s+(\w+\s+){0,3}open[\s-]+access)).*\barticle\s+processing\s+charges?\b`
    - `\bviews\s+expressed\b`
    - `\bfunders?\s+(had|have|played)\s+no\s+role\b`
    - `^\s*https?://\S+\s*$`
    - `^\W*((research\s+)?funding(\s+(statement|information|sources?))?|financial\s+(support|disclosures?)(\s+and\s+sponsorship)?|sources?\s+of\s+(funding|support)|grant\s+(support|information))\W*$`
    - `\bnone\s+(declared|reported|received|stated|to\s+(declare|report))\b`
    - `^\W*(study|research|project)\s+funding\W*$`
    - `\bwithout\s+the\s+receipt\s+of\b`
    - `\bcreative\s*commons`
    - `\bopen[\s-]+access\s+article\b`
    - `\bhow\s+to\s+cite\b`
    - `\b(redistribute|remix\w*)\b`
    - `\bgold\s+open\s+access\b`
    - `\bpeer\s+review\s+by\b`
- Only in a section whose title has (not its heading line):
  - Any of:
    - `\b(funding|funders?|financial\s+(support|disclosure)|grant\s+(support|information)|sources?\s+of\s+(funding|support))\b`
    - `^\W*(grants?|sponsorship|sponsors?|support)\W*$`
    - `^\W*financing\s+(information|statement)\W*$`
- Never in a section whose title has:
  - Any of:
    - `\b(competing|conflicts?|conflicting|dualit(y|ies))\b`
    - `\binterests?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `registration`

The study itself (or the trial it analyses) was registered

**Registry identifier**: a registry number counts next to words of registration or of the paper's own study, not when a review cites other trials by number

- Matches (case matters):
  - Any of:
    - `\bNCT\s?\d{8}\b`
    - `\bISRCTN\s?\d{6,}\b`
    - `\bCRD\s?\d{8,}\b`
    - `\bACTRN\s?\d{10,}`
    - `\bChiCTR[-\w]*\d{6,}`
    - `\bDRKS\s?\d{6,}`
    - `\bEudraCT\s*(number|no\.?)?\s*:?\s*\d{4}-\d{6}`
    - `\bUMIN\s?\d{6,}`
    - `\bjRCT[\w]*\d{6,}`
    - `\bCTRI/\d{4}/`
    - `\bIRCT\d{6,}`
    - `\bKCT\d{6,}`
    - `\bTCTR\d{6,}`
    - `\bPACTR\d{6,}`
    - `\bNTR\s?\d{3,}\b`
    - `\bINPLASY\s?\d{6,}`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\bPROSPERO\b`
    - `\bregist\w*`
    - `\b(this|our|the\s+(present|current))\s+(\w+\s+)?(study|trial|review|protocol|analysis)\b`
    - `\bidentifier\b`
- Never in the parts: discussion.
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Registered**

- Matches (case ignored):
  - Any of:
    - `\b(study|studies|trial|protocol|review|analys[ie]s|hypothes[ie]s|predictions?|experiments?|design|plan)\b[^.]{0,80}\b(was|were|is|has\s+been|have\s+been)\s+(prospectively\s+|retrospectively\s+|pre-?)?registered\b`
    - `\bpre-?registered\b`
    - `\bpre-?registration\b`
    - `\bregistered\s+(prospectively\s+|retrospectively\s+|(this|our|the)\s+(\w+\s+){1,3})?(prospectively\s+)?(with|in|at|on|to|by|via|through|under)\s+(the\s+)?(ClinicalTrials\.gov|PROSPERO|OSF|Open\s+Science\s+Framework|AsPredicted|INPLASY|(\w+\s+){0,3}(Clinical\s+)?Trials?\s+Regist\w+|International\s+Prospective\s+Register)`
    - `\b(trial|study|protocol|review)\s+registration\s*(number|no\.?|ID|identifier)?\s*[:.]?\s*\w`
    - `\bregistration\s+(number|no\.?|ID|identifier)\b`
- Not counted when the sentence has:
  - Any of:
    - `\bnot\s+(been\s+)?(prospectively\s+|pre-?)?registered\b`
    - `\bregistered\s+(nurses?|dietitians?|users?|patients?|participants?|voters?|trademarks?|charity)\b`
    - `\b(patients?|participants?|births?|cases?|deaths?)\s+(were|was)\s+registered\b`
    - `\bethic\w*`
    - `\b(review\s+)?board\b`
    - `\bIRB\b`
    - `\bpre-?registration\s+(\w+\s+){0,4}(programm?es?|education|courses?|students?|training|curricul\w+|nurs\w+|midwi\w+|degrees?|level)\b`
    - `\b(women|men|children|people|individuals|residents|who|which|results?|images?|scans?|volumes?|data)\s+(was|were|are|is)\s+(\w+\s+)?registered\b(?!\s+(with|in|at|on|to)\s+(the\s+)?(ClinicalTrials|PROSPERO|OSF|Open))`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `data_sharing`

The data of this study are available: a repository or accession, a supplement, or "the data are in the article"; "on request" is not Not counted: data that will not be public; a request or an approval in other words ("through the corresponding author", "after approval by the ethics board"), unless the sentence names a deposit or the paper itself; data promised for later, and in a data availability section any whole sentence, that name no place (a sentence cut at the end of a column may go on with the place; "a public repository" counts, as its name often stands in the next sentence, but not in a promise); the data of others (cited studies, named public databases); a sentence on code alone, or on a registration, protocol or checklist

**Data in a repository or accession**

- Matches (case ignored):
  - Any of:
    - `\b(data(\s*sets?)?|raw\s+data|sequenc\w+|reads|datasets?|maps?|models?|structures?|images?)\b[^.]{0,120}\b(deposited|available|accessible|uploaded|archived|submitted|shared|released|found|posted|hosted|stored|downloaded|obtained|accessed)\b[^.]{0,120}\b(osf\.io|Dryad|Zenodo|figshare|Figshare|OSF|Open\s+Science\s+Framework|GEO|Gene\s+Expression\s+Omnibus|SRA|Sequence\s+Read\s+Archive|ENA|European\s+Nucleotide\s+Archive|ArrayExpress|PRIDE|ProteomeXchange|MetaboLights|GenBank|DDBJ|BioProject|PDB|Protein\s+Data\s*Bank|EMDB|Electron\s+Microscopy\s+Data\s*Bank|Mendeley\s+Data|Harvard\s+Dataverse|Dataverse|ICPSR|UK\s+Data\s+Service|Synapse|OpenNeuro|repository|database\s+under|accession)\b`
    - `\bdata(\s*sets?)?\s+(are|is|were|was|can\s+be|have\s+been|has\s+been)\b[^.]{0,60}\b(GitHub|GitLab)\b`
    - `\b(we|authors?)\s+(have\s+)?(deposited|uploaded|archived|submitted|shared|released)\s+(\w+\s+){0,4}(data(\s*sets?)?|datasets?|sequences|reads)\b[^.]{0,80}\b(in|to|on|at|with)\b[^.]{0,40}\b(Dryad|Zenodo|figshare|OSF|GEO|SRA|ENA|ArrayExpress|PRIDE|GenBank|repository|Dataverse|Mendeley\s+Data)\b`
- Not counted when the sentence has:
  - Any of:
    - `^(?!.*(https?://|doi\.org/|osf\.io/))(.*?\b(up)?on\s+(reasonable\s+)?request\b|.*?\brequested\b|.*?\bfrom\s+the\s+(corresponding\s+)?authors?\b)`
    - `\bpreviously\s+published\b`
    - `(?<!\bbe\s)\b(obtained|downloaded|retrieved|collected|acquired|extracted|derived|integrated|reanaly[sz]ed|re-analy[sz]ed|sourced)\s+(from|via|through|using)\b`
    - `\b(were|was)\s+from\b`
    - `\bpublicly\s+available\s+(data|datasets?|databases?)\b`
    - `\b(not|cannot|never)\s+((be|been|made|publicly|publically|openly|freely|anticipated|expected|planned|to|currently|yet|readily)\s+){1,5}(available|accessible|shared)\b`
    - `\bnot\s+include\s+any\s+data\b`
    - `^(?!.*\b(accession|PRJ\w+\d|GSE\d+|Zenodo|figshare|Dryad|osf|deposited|uploaded|our)\b).*\b(TCGA|The\s+Cancer\s+Genome\s+Atlas|GTEx|NHANES|MIMIC-?(II|III|IV)|mimic\.mit\.edu|UK\s*Biobank|SEER|Surveillance,\s+Epidemiology,?\s+and\s+End\s+Results|Demographic\s+and\s+Health\s+Surveys?|FinnGen|FDA\s+Adverse\s+Event\s+Reporting|FAERS|Open\s*GWAS|Global\s+Burden\s+of\s+Disease|Human\s+Connectome\s+Project|Alzheimer.s\s+Disease\s+Neuroimaging)\b`
    - `^(?!.*\b(data(\s*sets?)?|datasets?|materials?|files?)\b).*\b((pre-?)?regist(ered|ration)|protocols?|checklists?)\b`
    - `^(?!.*(https?:|www\.|\bdoi\b|\b10\.\d{4}|\[\d|\b(articles?|papers?|manuscript|text|tables?|figures?|appendi\w+|supplement\w*|supporting|additional\s+(files?|materials?)|accessions?|PRJ\w+\d|GSE\d+|GitHub|GitLab|osf|Zenodo|figshare|Dryad|Dataverse|Mendeley|web\s*(site|page)s?|address|below|urls?|portal|homepage|archives?|links?|(available|found)\s+here)\b|\b(in|within)\s+(this|the)\s+(published\s+)?(review|publication|report)\b|\b(institutional|university|our|journal)\s+(\w+\s+)?repositor|(?-i:\b([Ii]n|[Aa]t|[Ff]rom|[Vv]ia|[Tt]hrough|[Uu]nder|[Oo]n|[Bb]y|[Tt]o|[Ww]ith|[Uu]sing)\s+(the\s+)?([a-z]+\s+){0,3}(?!January|February|March|April|May|June|July|August|September|October|November|December|COVID|Covid)[A-Z]|\([A-Z]{3,})))(?=.*[.;)]\W*$).*\b((will|shall|would)\s+be|to\s+be)\s+((made|publicly|freely|openly|fully)\s+){0,3}(available|accessible|shared|released|deposited|uploaded|published|open)\b`
    - `^(?!.*(https?:|www\.|\bdoi\b|\b10\.\d{4}|\[\d|\b(articles?|papers?|manuscript|text|tables?|figures?|appendi\w+|supplement\w*|supporting|additional\s+(files?|materials?)|accessions?|PRJ\w+\d|GSE\d+|GitHub|GitLab|osf|Zenodo|figshare|Dryad|Dataverse|Mendeley|web\s*(site|page)s?|address|below|urls?|portal|homepage|archives?|links?|(available|found)\s+here)\b|\b(in|within)\s+(this|the)\s+(published\s+)?(review|publication|report)\b|\b(institutional|university|our|journal)\s+(\w+\s+)?repositor|(?-i:\b([Ii]n|[Aa]t|[Ff]rom|[Vv]ia|[Tt]hrough|[Uu]nder|[Oo]n|[Bb]y|[Tt]o|[Ww]ith|[Uu]sing)\s+(the\s+)?([a-z]+\s+){0,3}(?!January|February|March|April|May|June|July|August|September|October|November|December|COVID|Covid)[A-Z]|\([A-Z]{3,})))(?=.*[.;)]\W*$).*\bbe\s+((made|publicly|freely|openly|fully)\s+){1,3}(available|accessible|shared|released|deposited|uploaded|published|open)\b[^.]{0,60}\b(when|once|after|upon|following)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Data in a repository or accession**: a DOI of a data repository (Dryad, Zenodo, figshare, ...) given with no data words; not when the sentence names code and no data, or in a section on code alone ("Code availability"): such DOIs often share only the analysis code

- Matches (case ignored):
  - `\bdoi\.org/10\.(5061|5281|6084|17632|7910|17605|3886)/`
- Not counted when the sentence has:
  - Any of:
    - `^(?!.*(https?://|doi\.org/|osf\.io/))(.*?\b(up)?on\s+(reasonable\s+)?request\b|.*?\brequested\b|.*?\bfrom\s+the\s+(corresponding\s+)?authors?\b)`
    - `\bpreviously\s+published\b`
    - `(?<!\bbe\s)\b(obtained|downloaded|retrieved|collected|acquired|extracted|derived|integrated|reanaly[sz]ed|re-analy[sz]ed|sourced)\s+(from|via|through|using)\b`
    - `\b(were|was)\s+from\b`
    - `\bpublicly\s+available\s+(data|datasets?|databases?)\b`
    - `^(?!.*\b(data(\s*sets?)?|datasets?|raw|sequenc\w+|reads|maps?|models?|structures?|images?|materials?|files?|supplement\w*|supporting\s+information|checklists?)\b).*\b(codes?|scripts?|source\s+code|software|notebooks?|pipelines?|packages?|syntax)\b`
    - `\b(not|cannot|never)\s+((be|been|made|publicly|publically|openly|freely|anticipated|expected|planned|to|currently|yet|readily)\s+){1,5}(available|accessible|shared)\b`
    - `\bnot\s+include\s+any\s+data\b`
    - `^(?!.*\b(data(\s*sets?)?|datasets?|materials?|files?)\b).*\b((pre-?)?regist(ered|ration)|protocols?|checklists?)\b`
- Never in a section whose title has:
  - `^(?!.*\b(data|materials?)\b).*\b(code|software)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Accession number**: an accession number with words of depositing this study's data

- Matches (case ignored):
  - Any of:
    - `\baccession\s+(numbers?|codes?|nos?\.?|IDs?)\b[^.]{0,40}\w*\d`
    - `\b(PRJNA|PRJEB|PRJDB|PRJCA|SRP|ERP|GSE|PXD|E-MTAB-|EMD-?)\s?\d{3,}`
- Not counted when the sentence has:
  - Any of:
    - `\b(up)?on\s+(reasonable\s+)?request\b`
    - `(?<!\bbe\s)\b(obtained|downloaded|retrieved|collected|acquired|extracted|derived|integrated|reanaly[sz]ed|re-analy[sz]ed|sourced)\s+(from|via|through|using)\b`
    - `\b(were|was)\s+from\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\bdeposited\b`
    - `\bsubmitted\b`
    - `\buploaded\b`
    - `\barchived\b`
    - `\bhave\s+been\s+made\b`
    - `\bhas\s+been\s+made\b`
    - `\bare\s+available\b`
    - `\bis\s+available\b`
    - `\bwill\s+be\s+available\b`
    - `\bdata\s+availability\b`
    - `\bgenerated\s+(in|during)\s+this\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Data in the article or its supplements**

- Matches (case ignored):
  - Any of:
    - `\b(all\s+(the\s+)?(\w+\s+)?data|the\s+(raw\s+|original\s+|underlying\s+)?data(\s*sets?)?\s+(that\s+)?(supporting|underlying|generated|analy[sz]ed|used|presented|supported|of\s+this)|datasets?\s+(generated|analy[sz]ed|supporting|used))\b[^.]{0,120}\b(are|is|were|have\s+been|has\s+been)\s+(all\s+)?((included|contained|available|provided|presented|found|present)\s+)?(with)?in\s+(this|the)\s+(article|paper|manuscript|published\s+article|supplementary|supporting|additional)\b`
    - `\bdata\s+(is|are)\s+contained\s+within\s+the\s+(article|paper)\b`
    - `\bsource\s+data\s+(are|is)\s+provided\s+with\s+this\s+(paper|article)\b`
    - `\b(data|datasets?)\b[^.]{0,80}\b(within|in)\s+the\s+(paper|article|manuscript)\s+(and|or|and/or)\s+its\s+(supporting|supplementary)\b`
- Not counted when the sentence has:
  - Any of:
    - `\b(up)?on\s+(reasonable\s+)?request\b`
    - `\brequested\b`
    - `\bnot\s+(publicly\s+)?available\b`
    - `\b(cannot|can\s*not|could\s+not)\s+be\s+(\w+\s+)?(shared|made)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Data availability section**: a data availability section that names no request ("Not applicable" no)

- Matches (case ignored):
  - Any of:
    - `\bavailable\b`
    - `\bdeposited\b`
    - `\bincluded\b`
    - `\bprovided\b`
    - `\baccessible\b`
    - `\bfound\b`
    - `\bcontained\b`
- Not counted when the sentence has:
  - Any of:
    - `\b(up)?on\s+(reasonable\s+)?request\b`
    - `\brequested\b`
    - `\bfrom\s+the\s+(corresponding\s+)?authors?\b`
    - `\bnot\s+(publicly\s+|openly\s+)?(be\s+)?(available|shared|accessible)\b`
    - `\b(cannot|can\s*not|could\s+not)\s+be\s+(\w+\s+)?(shared|made)\b`
    - `\bno\s+(new\s+)?data\s+were\b`
    - `\bnot\s+applicable\b`
    - `\bconfidential`
    - `\brestrict`
    - `\bmade\s+available\s+by\s+the\s+authors\b`
    - `\bwithout\s+undue\s+reservation\b`
    - `\bonly\s+be\s+(made\s+)?available\b`
    - `\b(when|if)\s+required\b`
    - `^\W*(the\s+)?(associated\s+|analysis\s+)?(code|scripts?|software)\b`
    - `\b(come|came|comes)\s+from\b`
    - `\balready\s+publicly\s+available\b`
    - `\b(obtained|downloaded|retrieved|integrated|derived)\s+from\b`
    - `\bpublicly\s+available\s+(data|datasets?|databases?)\b`
    - `\b(not|cannot|never)\s+((be|been|made|publicly|publically|openly|freely|anticipated|expected|planned|to|currently|yet|readily)\s+){1,5}(available|accessible|shared)\b`
    - `\bnot\s+include\s+any\s+data\b`
    - `^(?!.*(https?://|doi\.org/|osf\.io/|\b(article|paper|manuscript|text)\b|supplement|supporting|additional\s+file)).*(\brequests?\b|\b(with|through|contact\w*|e-?mail\w*(\s+to)?)\s+(the\s+)?(\w+\s+)?(corresponding\s+|lead\s+)?(authors?|contact)\b)`
    - `^(?!.*(\b(article|paper|manuscript|text|deposited|accession|repositor\w+)\b|doi\.org/|osf\.io/|supplement|supporting|additional\s+file)).*(\b(upon|after|on|with|subject\s+to|requir\w+|following|contingent\s+on|obtain\w*)\s+(\w+\s+){0,3}(approv\w+|permission|consent|agreement)\b|\bqualified\s+researchers\b|\bavailable\s+(only\s+)?(for|to)\s+(\w+\s+)?(staff|members|employees)\b)`
    - `^(?!.*(\b(article|paper|manuscript|text|deposited|accession|repositor\w+)\b|doi\.org/|osf\.io/|supplement|supporting|additional\s+file)).*(\b(in|from|at|within)\s+(the\s+)?(\w+\s+)?(cited|included|corresponding|original|primary|referenced)\s+(\w+\s+)?(references|publications|papers|articles|studies|sources)\b|\breferences\s+(section|list|to\s+open)\b)`
    - `\bpublicly\s+accessible\s+(data|datasets?|databases?)\b`
    - `\b(publicly|openly)\s+(accessible|available)\s+data\s+sets?\b`
    - `^(?!.*\b(accession|PRJ\w+\d|GSE\d+|Zenodo|figshare|Dryad|osf|deposited|uploaded|our)\b).*\b(TCGA|The\s+Cancer\s+Genome\s+Atlas|GTEx|NHANES|MIMIC-?(II|III|IV)|mimic\.mit\.edu|UK\s*Biobank|SEER|Surveillance,\s+Epidemiology,?\s+and\s+End\s+Results|Demographic\s+and\s+Health\s+Surveys?|FinnGen|FDA\s+Adverse\s+Event\s+Reporting|FAERS|Open\s*GWAS|Global\s+Burden\s+of\s+Disease|Human\s+Connectome\s+Project|Alzheimer.s\s+Disease\s+Neuroimaging)\b`
    - `^(?!.*\b(data\w*|raw|sequenc\w+|materials?|files?|supplement\w*|images?|information|resources?)\b).*\b(codes?|scripts?|software|packages?|algorithms?|docker|github)\b`
    - `^(?!.*\b(data(\s*sets?)?|datasets?|materials?|files?)\b).*\b((pre-?)?regist(ered|ration)|protocols?|checklists?)\b`
    - `^(?!.*(https?:|www\.|\bdoi\b|\b10\.\d{4}|\[\d|\b(articles?|papers?|manuscript|text|tables?|figures?|appendi\w+|supplement\w*|supporting|additional\s+(files?|materials?)|accessions?|PRJ\w+\d|GSE\d+|GitHub|GitLab|osf|Zenodo|figshare|Dryad|Dataverse|Mendeley|web\s*(site|page)s?|address|below|urls?|portal|homepage|archives?|links?|(available|found)\s+here)\b|\b(in|within)\s+(this|the)\s+(published\s+)?(review|publication|report)\b|\b(institutional|university|our|journal)\s+(\w+\s+)?repositor|(?-i:\b([Ii]n|[Aa]t|[Ff]rom|[Vv]ia|[Tt]hrough|[Uu]nder|[Oo]n|[Bb]y|[Tt]o|[Ww]ith|[Uu]sing)\s+(the\s+)?([a-z]+\s+){0,3}(?!January|February|March|April|May|June|July|August|September|October|November|December|COVID|Covid)[A-Z]|\([A-Z]{3,})))(?=.*[.;)]\W*$).*\b((will|shall|would)\s+be|to\s+be)\s+((made|publicly|freely|openly|fully)\s+){0,3}(available|accessible|shared|released|deposited|uploaded|published|open)\b`
    - `^(?!.*(https?:|www\.|\bdoi\b|\b10\.\d{4}|\[\d|\b(articles?|papers?|manuscript|text|tables?|figures?|appendi\w+|supplement\w*|supporting|additional\s+(files?|materials?)|accessions?|PRJ\w+\d|GSE\d+|GitHub|GitLab|osf|Zenodo|figshare|Dryad|Dataverse|Mendeley|web\s*(site|page)s?|address|below|urls?|portal|homepage|archives?|links?|(available|found)\s+here)\b|\b(in|within)\s+(this|the)\s+(published\s+)?(review|publication|report)\b|\b(institutional|university|our|journal)\s+(\w+\s+)?repositor|(?-i:\b([Ii]n|[Aa]t|[Ff]rom|[Vv]ia|[Tt]hrough|[Uu]nder|[Oo]n|[Bb]y|[Tt]o|[Ww]ith|[Uu]sing)\s+(the\s+)?([a-z]+\s+){0,3}(?!January|February|March|April|May|June|July|August|September|October|November|December|COVID|Covid)[A-Z]|\([A-Z]{3,})))(?=.*[.;)]\W*$).*\bbe\s+((made|publicly|freely|openly|fully)\s+){1,3}(available|accessible|shared|released|deposited|uploaded|published|open)\b[^.]{0,60}\b(when|once|after|upon|following)\b`
    - `^(?!.*(https?:|www\.|\bdoi\b|\b10\.\d{4}|\[\d|\b(articles?|papers?|manuscript|text|tables?|figures?|appendi\w+|supplement\w*|supporting|additional\s+(files?|materials?)|accessions?|PRJ\w+\d|GSE\d+|GitHub|GitLab|osf|Zenodo|figshare|Dryad|Dataverse|Mendeley|web\s*(site|page)s?|address|below|urls?|portal|homepage|archives?|links?|(available|found)\s+here)\b|\b(in|within)\s+(this|the)\s+(published\s+)?(review|publication|report)\b|\b(institutional|university|our|journal)\s+(\w+\s+)?repositor|(?-i:\b([Ii]n|[Aa]t|[Ff]rom|[Vv]ia|[Tt]hrough|[Uu]nder|[Oo]n|[Bb]y|[Tt]o|[Ww]ith|[Uu]sing)\s+(the\s+)?([a-z]+\s+){0,3}(?!January|February|March|April|May|June|July|August|September|October|November|December|COVID|Covid)[A-Z]|\([A-Z]{3,})|repositor|\bservers?\b))(?=.*[.;)]\W*$)`
- Only in a section whose title has (not its heading line):
  - Any of:
    - `\b(data|materials?)\b[^|]{0,40}\b(availability|sharing|access)\b`
    - `\bavailability\s+of\s+(data|supporting\s+data)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `code_sharing`

The authors' own analysis code is available; "on request" and naming the software are not

**Code available**: code (scripts, a pipeline) said to be available somewhere; a tool of others cited by its GitHub address is not the authors' code

- Matches (case ignored):
  - Any of:
    - `\b(codes?|scripts?|source\s+code|syntax|notebooks?|pipeline|software|(R|Python|software|open[\s-]source)[\s-]packages?|toolkit|toolbox|implementation\s+of|workflows?|Shiny\s+app|replication\s+(package|files|materials))\b[^.]{0,120}\b(available|deposited|accessible|accessed|released|shared|provided|hosted|found|archived|installed|downloaded|posted|maintained|stored)\b[^.]{0,120}\b(GitHub|GitLab|Bitbucket|Zenodo|figshare|OSF|Open\s+Science\s+Framework|Code\s+Ocean|CRAN|PyPI|Bioconductor|repository|supplement\w*|https?://|github\.com)`
    - `\b(GitHub|GitLab|Zenodo|OSF|repository)\b[^.]{0,80}\b(code|scripts?)\b[^.]{0,40}\b(used|to\s+(reproduce|replicate|run|perform))`
- Not counted when the sentence has:
  - Any of:
    - `^(?!.*(https?://|doi\.org/|github\.com))(.*?\b(up)?on\s+(reasonable\s+)?request\b|.*?\bfrom\s+the\s+(corresponding\s+)?authors?\b)`
    - `\b(does|do|did)\s+not\s+report\s+(any\s+)?(original|custom|new)\s+code\b`
    - `^(?!.*\b(custom|our|own|analysis|analytic)\s+(code|scripts?)\b|.*\b(code|scripts?)\s+(that|which)\s+(was|were)\s+used\b).*\b(was|were)\s+(used|performed)\b`
    - `\bICD\b`
    - `\bICD-?\d`
    - `\bInternational\s+Classification\s+of\s+Diseases\b`
    - `\b(diagnos\w+|diagnostic|procedure|billing|CPT|ATC|drug|claims?)\s+codes?\b`
    - `\bcode\s+(tree|book|descriptions?)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Code availability section**

- Matches (case ignored):
  - Any of:
    - `\bcode\b`
    - `\bcodes\b`
    - `\bscripts?\b`
    - `\bsoftware\b`
    - `\bpipeline\b`
    - `\bnotebooks?\b`
    - `\bgithub\b`
    - `\bgitlab\b`
- Not counted when the sentence has:
  - Any of:
    - `\b(up)?on\s+(reasonable\s+)?request\b`
    - `\bnot\s+applicable\b`
    - `\bno\s+(custom|original|new)\s+code\b`
    - `\b(does|do|did)\s+not\s+report\s+(any\s+)?(original|custom|new)\s+code\b`
    - `\bnot\s+(publicly\s+)?available\b`
    - `\baccession\s+codes?\b`
    - `\b(was|were)\s+used\b`
- Only in a section whose title has (not its heading line):
  - `\b(code|software)\b[^|]{0,40}\b(availability|sharing)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `reporting_guideline`

The paper says it followed a reporting guideline

**Reporting guideline followed**

- Matches (case matters):
  - Any of:
    - `\bCONSORT\b`
    - `\bPRISMA(-\w+)?\b`
    - `\bSTROBE\b`
    - `\bSTARD\b`
    - `\bTRIPOD\b`
    - `\bCOREQ\b`
    - `\bSRQR\b`
    - `\bSPIRIT\b`
    - `\bARRIVE\b`
    - `\bCARE\b`
    - `\bCHEERS\b`
    - `\bSQUIRE\b`
    - `\bAGREE\b`
    - `\bRECORD\b`
    - `\bMOOSE\b`
    - `\bENTREQ\b`
    - `\bSTREGA\b`
    - `\bREMARK\b`
    - `\bMIAME\b`
    - `\bGRIPP2?\b`
    - `\bTREND\b`
    - `\bCHERRIES\b`
    - `\bRIGHT\b`
    - `\bPRISMA-ScR\b`
    - `\bPRISMA-P\b`
    - `\bSAMPL\b`
    - `\bMDAR\b`
    - `\bSTROCSS\b`
    - `\bPROCESS\b`
    - `\bRAMESES\b`
    - `\bJARS\b`
    - `\bCROSS\b`
    - `\bGATHER\b`
    - `\bMIBBI\b`
    - `\bSTREAM\b`
    - `\bSWiM\b`
- Not counted when the sentence has:
  - Any of (a guideline used to judge the reporting of other studies):
    - `\b(assess\w*|evaluat\w*|apprais\w*|rat(ed|ing))\b[^.]{0,60}\b(quality\s+of\s+(the\s+)?reporting|reporting\s+quality|adherence|compliance)\b`
    - `(?-i:\bCRUI-CARE\b|\b[A-Z]{4,}\s+CARE\b|\bCARE\)?\s+(AND|OF|FOR|IN|model)\b|\bPROCESS\s+(macro|model|Model)\b)`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\bguidelines?\b`
    - `\bstatement\b`
    - `\bchecklist\b`
    - `\breporting\b`
    - `\bfollowed\b`
    - `\badhered\b`
    - `\baccording\b`
    - `\baccordance\b`
    - `\bcomplie[sd]\b`
    - `\bcompliance\b`
    - `\bconform\w*\b`
    - `\bin\s+line\s+with\b`
    - `\brecommendations?\b`
    - `\bguided\b`
    - `\bbased\s+on\b`
    - `\bflow\s*charts?\b`
    - `\bflowcharts?\b`
    - `\b(flow\s*)?diagrams?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Reporting guideline named in full**: the full name of a guideline, without its acronym

- Matches (case ignored):
  - Any of:
    - `\bconsolidated\s+standards\s+of\s+reporting\s+trials`
    - `\bpreferred\s+reporting\s+items\s+for\s+systematic`
    - `\bstrengthening\s+the\s+reporting\s+of\s+observational`
    - `\bstandards\s+for\s+(the\s+)?reporting\s+(of\s+)?(diagnostic\s+accuracy|qualitative\s+research)`
    - `\bconsolidated\s+criteria\s+for\s+reporting\s+qualitative`
    - `\breporting\s+of\s+in\s+vivo\s+experiments`
    - `\btransparent\s+reporting\s+of\s+a\s+multivariable`
    - `\bconsolidated\s+health\s+economic\s+evaluation\s+reporting`
- Not counted when the sentence has:
  - `\b(assess\w*|evaluat\w*|apprais\w*|rat(ed|ing))\b[^.]{0,60}\b(quality\s+of\s+(the\s+)?reporting|reporting\s+quality|adherence|compliance)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## General rules

These apply to every item.

### `items`

Value: `items_transparency.yaml`

### `include_parts`

The whole paper except the title, keywords, references and floats: these statements are mostly in the back matter (and the front-matter notes, read as back matter), registration often in the abstract.

Value: `abstract`, `introduction`, `methods`, `results`, `discussion`, `other`, `unknown`, `back_matter`

### `dimension_sections`

Figure captions are read for the reporting guideline only: a flow diagram named after a guideline ("CONSORT flow diagram") counts as following it.

- `reporting_guideline`: `^\s*(fig(ure)?s?\b|fig\.)`

### `scope_rules`

- `lookback_sentences`: `1`
- `lookahead_sentences`: `1`
- `allow_heading_scope`: `True`
- `clause_delimiters`: `;`
- `negation_window`: `5`
- `bracket_isolates_negation`: `True`

### `negation_pattern`

Any of:

- `\bnot(?!\s+only\b)\b`
- `\bno\b`
- `\bnever\b`
- `\bwithout\b`
- `\bneither\b`
- `\bnor\b`
- `\bnone\b`

### `negation_after_needs`

Any of:

- `\b(was|were|is|are|be|been|being|did|does|do|had|has|have|could|would|will|should|can|may|might|received)\s+$`
