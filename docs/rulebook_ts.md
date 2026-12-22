# Rule book: Thematic Synthesis (Thomas & Harden 2008)

Profile version 0.3.0.dev0, items version 0.3.0.dev0. Made with `methodtrace rulebook` from `thematic_synthesis.yaml` and `items_ts.yaml`; do not edit by hand (change the profile or the items and make it again).

How to read it: for each item, *Reported if* and *Not if* are the definition a person uses; *What the tool counts* is the rule the tool follows. Patterns are regular expressions, split into their alternatives: `\b` is a word edge, `\s+` one or more spaces, `\w*` any letters, `(a|b)` a or b, `?` optional, `[^.;]{0,60}?` up to 60 characters within the sentence. Phrases (`phrases:` in the profile, see `methodtrace phrase --help`) are shown as written, with the pattern they become. A row is counted only in the parts of the paper listed in `include_parts`, in figures those parts cite (`include_cited_floats`; tables are left out, although the definitions count tables a part cites, since those tables often list the included studies) and, for the dimensions in `dimension_sections`, in those sections (see General rules). The tool also writes rows for any profile entries that no active item uses (such as entries kept for draft or retired items); the paper x item table counts active items only.

## Tools, by what they were used for

### Tool for managing references or removing duplicates

Id `tool_reference_management`; status active.

**Reported if:** The paper names software used to store references or remove duplicates (e.g. EndNote, Zotero).

**Not if:** The paper only says duplicates were removed, without naming software.

**What the tool counts** (dimension `tools`, use `reference_management`):

Any tool (see Tools) whose use is `reference_management`.

- Use words (`tool_uses`), any of:
  - phrase `duplicat*/deduplicat*/de-duplicat*` = `\b(?:duplicat\w*|deduplicat\w*|de\-duplicat\w*)\b`
  - phrase `reference/citation manag*` = `\b(?:reference|citation)[\s\-\u2010\u2011\u2013]+manag\w*\b`
  - phrase `bibliograph*` = `\bbibliograph\w*\b`
  - phrase `references/records/citations were/was imported/exported/stored/managed` = `\b(?:references|records|citations)[\s\-\u2010\u2011\u2013]+(?:were|was)[\s\-\u2010\u2011\u2013]+(?:imported|exported|stored|managed)\b`
  - phrase `search results were/was imported/exported/stored/managed` = `\bsearch[\s\-\u2010\u2011\u2013]+results[\s\-\u2010\u2011\u2013]+(?:were|was)[\s\-\u2010\u2011\u2013]+(?:imported|exported|stored|managed)\b`
  - phrase `abstracts/records/citations/references/titles/searches [identified] were/was ...1 imported/exported/stored/managed/extracted/downloaded/saved/entered/uploaded` = `\b(?:abstracts|records|citations|references|titles|searches)(?:[\s\-\u2010\u2011\u2013]+identified)?[\s\-\u2010\u2011\u2013]+(?:were|was)(?:[\s\-\u2010\u2011\u2013]+[^\s\-\u2010\u2011\u2013.;]+){0,1}?[\s\-\u2010\u2011\u2013]+(?:imported|exported|stored|managed|extracted|downloaded|saved|entered|uploaded)\b` ("Abstracts identified were extracted to an EndNote database" (a longer use phrase wins over a use word inside it))
  - phrase `search results [identified] were/was ...1 imported/exported/stored/managed/extracted/downloaded/saved/entered/uploaded` = `\bsearch[\s\-\u2010\u2011\u2013]+results(?:[\s\-\u2010\u2011\u2013]+identified)?[\s\-\u2010\u2011\u2013]+(?:were|was)(?:[\s\-\u2010\u2011\u2013]+[^\s\-\u2010\u2011\u2013.;]+){0,1}?[\s\-\u2010\u2011\u2013]+(?:imported|exported|stored|managed|extracted|downloaded|saved|entered|uploaded)\b`
  - phrase `manage/managed/manages/managing/organise/organised/organises/organising/organize/organized/organizes/organizing [the/all] references/citations/records/search/searches/bibliograph*` = `\b(?:manage|managed|manages|managing|organise|organised|organises|organising|organize|organized|organizes|organizing)(?:[\s\-\u2010\u2011\u2013]+(?:the|all))?[\s\-\u2010\u2011\u2013]+(?:references|citations|records|search|searches|bibliograph\w*)\b` ("used to manage citations", "to organize the search")
  - phrase `manage/managed/manages/managing/organise/organised/organises/organising/organize/organized/organizes/organizing [the/all] search results` = `\b(?:manage|managed|manages|managing|organise|organised|organises|organising|organize|organized|organizes|organizing)(?:[\s\-\u2010\u2011\u2013]+(?:the|all))?[\s\-\u2010\u2011\u2013]+search[\s\-\u2010\u2011\u2013]+results\b`

### Tool for screening records

Id `tool_screening`; status active.

**Reported if:** The paper names software used to screen titles, abstracts or full texts (e.g. Covidence, Rayyan, a spreadsheet).

**Not if:** The paper only describes screening, without naming software.

**What the tool counts** (dimension `tools`, use `screening`):

Any tool (see Tools) whose use is `screening`.

- Use words (`tool_uses`), any of:
  - `(?<!met\sthe\s)(?<!meet\sthe\s)(?<!meeting\sthe\s)(?<!fulfilled\sthe\s)(?<!fulfilling\sthe\s)\binclusion\s+criteria\b` ("studies that met the inclusion criteria were coded" describes the studies, not a screening step)
  - phrase `screen/screens/screened/screening` = `\b(?:screen|screens|screened|screening)\b`
  - phrase `title/titles and abstract/abstracts` = `\b(?:title|titles)[\s\-\u2010\u2011\u2013]+and[\s\-\u2010\u2011\u2013]+(?:abstract|abstracts)\b`
  - phrase `full text/texts` = `\bfull[\s\-\u2010\u2011\u2013]+(?:text|texts)\b`
  - phrase `fulltext/fulltexts` = `\b(?:fulltext|fulltexts)\b`
  - phrase `eligib*` = `\beligib\w*\b`
  - phrase `selection` = `\bselection\b`

### Tool for data extraction

Id `tool_data_extraction`; status active.

**Reported if:** The paper names software or a spreadsheet used to extract or chart data from the included studies (study details such as design, participants, context). Taking the findings text into software to code it is analysis (tool_analysis), not data extraction. Exception (items 0.5.5) - the paper says study characteristics (participants, setting and so on) were extracted as NVivo case attributes (or classifications); then record it here as well.

**Not if:** A data extraction form is mentioned, but not the software it was made in.

**What the tool counts** (dimension `tools`, use `data_extraction`):

Any tool (see Tools) whose use is `data_extraction`.

- Use words (`tool_uses`), any of:
  - phrase `extract*` = `\bextract\w*\b`
  - phrase `data charting` = `\bdata[\s\-\u2010\u2011\u2013]+charting\b`
  - phrase `charted/charting [the] data` = `\b(?:charted|charting)(?:[\s\-\u2010\u2011\u2013]+the)?[\s\-\u2010\u2011\u2013]+data\b`
  - phrase `case/source attribute/attributes/classification/classifications` = `\b(?:case|source)[\s\-\u2010\u2011\u2013]+(?:attribute|attributes|classification|classifications)\b` (study characteristics stored as NVivo case attributes)

### Tool for recording quality appraisal

Id `tool_quality_appraisal`; status active.

**Reported if:** The paper names software used to record or manage the appraisal.

**Not if:** Only the appraisal checklist is named (e.g. CASP). A checklist is not software.

**What the tool counts** (dimension `tools`, use `quality_appraisal`):

Any tool (see Tools) whose use is `quality_appraisal`.

- Use words (`tool_uses`), any of:
  - phrase `apprais*` = `\bapprais\w*\b`
  - phrase `quality assessment` = `\bquality[\s\-\u2010\u2011\u2013]+assessment\b`
  - phrase `risk of bias` = `\brisk[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+bias\b`

### Tool for coding or analysis

Id `tool_analysis`; status active.

**Reported if:** The paper names software or a manual method used to code or analyse the findings (e.g. NVivo, coding by hand). Taking the findings (or the text, or the results) of the studies into software counts here when the sentences around it describe coding or thematic analysis ("findings were extracted verbatim and imported into NVivo", then coded) - use_basis context, or stated if the same sentence says so. Not data extraction (items 0.5.5). Definition a (items 0.7.0, after evaluation round 2) - taking the findings into analysis software is analysis in itself, even if the paper says "extracted into"; use_basis context unless the same sentence names the coding.

**Not if:** The paper says software was "used for the review" or "to manage the data" without saying for which step (record it under tool_use_unspecified).

**What the tool counts** (dimension `tools`, use `analysis`):

Any tool (see Tools) whose use is `analysis`.

- Use words (`tool_uses`), any of:
  - phrase `analys*/analyz*` = `\b(?:analys\w*|analyz\w*)\b`
  - phrase `code/codes/coded/coding` = `\b(?:code|codes|coded|coding)\b`
  - phrase `theme/themes/thematic` = `\b(?:theme|themes|thematic)\b`
  - phrase `synthes*` = `\bsynthes\w*\b`

### Tool for keeping a record of the work

Id `tool_record_keeping`; status active.

**Reported if:** The paper names software used to keep a record of the review process, such as keeping track of studies or decisions, documenting decisions, a log, an audit trail or a reflexive journal (e.g. "kept a log of reflexive questions within NVivo"; "all screening decisions were documented using EPPI-Reviewer").

**Not if:** Software only "used to manage the data" (record it under tool_use_unspecified). Documenting screening decisions in software is record keeping, not tool_screening, unless the paper says the screening itself was done in it. Keeping track of studies does not by itself mean the software was used to extract data or appraise quality; record those only if the paper says the step was done in it.

**What the tool counts** (dimension `tools`, use `record_keeping`):

Any tool (see Tools) whose use is `record_keeping`.

Keeping a record of the work: tracking decisions or studies, logs, audit trails, reflexive journals. Not a step of the review, but a stated use. "Memo" is left out: memos are often part of the analysis.

- `object_window`: `6` (step words up to this many words after a record-keeping word, in a phrase that starts with "of", "on", "about" or "for", are what was recorded ("keep track of ... the quality assessment process"), not uses of their own; "and to ..." starts a new phrase)
- `object_lead`: `(of|on|about|for)\b`
- `object_stop`: `\b(and|or)\s+(to|for|in|with|by)\b`
- Use words (`tool_uses`), any of:
  - phrase `keep/keeps/keeping [a] track` = `\b(?:keep|keeps|keeping)(?:[\s\-\u2010\u2011\u2013]+a)?[\s\-\u2010\u2011\u2013]+track\b`
  - phrase `kept [a] track` = `\bkept(?:[\s\-\u2010\u2011\u2013]+a)?[\s\-\u2010\u2011\u2013]+track\b`
  - phrase `track/tracked/tracking [of] decisions/changes/progress` = `\b(?:track|tracked|tracking)(?:[\s\-\u2010\u2011\u2013]+of)?[\s\-\u2010\u2011\u2013]+(?:decisions|changes|progress)\b`
  - phrase `log/logs/logbook/logbooks` = `\b(?:log|logs|logbook|logbooks)\b`
  - phrase `audit trail/trails` = `\baudit[\s\-\u2010\u2011\u2013]+(?:trail|trails)\b`
  - phrase `reflexive/reflective/research/researcher/field journal/journals/diary/diaries/notes` = `\b(?:reflexive|reflective|research|researcher|field)[\s\-\u2010\u2011\u2013]+(?:journal|journals|diary|diaries|notes)\b`
  - phrase `decision record/records/trail/trails` = `\bdecision[\s\-\u2010\u2011\u2013]+(?:record|records|trail|trails)\b`
  - phrase `documented using/in/with/on` = `\bdocumented[\s\-\u2010\u2011\u2013]+(?:using|in|with|on)\b` ("all decisions were documented using EPPI-Reviewer" (record keeping, not screening))
  - phrase `documented by means of` = `\bdocumented[\s\-\u2010\u2011\u2013]+by[\s\-\u2010\u2011\u2013]+means[\s\-\u2010\u2011\u2013]+of\b`

### Tool named, but not what it was used for

Id `tool_use_unspecified`; status active.

**Reported if:** The paper names a tool but does not say for which step it was used, not even in the heading or the sentences around it (e.g. "Data were managed in NVivo", "We used Covidence"). Also the text or findings of the studies imported into software with no analysis or extraction described in that sentence or the sentences around it (items 0.5.5).

**Not if:** The step can be seen from the heading or the sentences around it (then record the tool under that step, with use_basis context).

**What the tool counts** (dimension `tools`, use `unspecified`):

Any tool (see Tools) whose use is `unspecified`.

Words that name no step of the review. If one of these is the nearest use word, the paper does not say what the tool was used for: the use is "unspecified" (unless sentences around it or the heading name a use; then use_basis is "context"). "References were managed" is still reference management: a generic word inside a specific use word does not count.

- Kind: generic.
- Use words (`tool_uses`), any of:
  - phrase `manage/managed/manages/managing/management` = `\b(?:manage|managed|manages|managing|management)\b`
  - phrase `organise/organised/organises/organising/organisation/organize/organized/organizes/organizing/organization` = `\b(?:organise|organised|organises|organising|organisation|organize|organized|organizes|organizing|organization)\b`
  - phrase `store/stored/stores/storing/storage` = `\b(?:store|stored|stores|storing|storage)\b`
  - phrase `support/supported/supports/supporting` = `\b(?:support|supported|supports|supporting)\b`
  - phrase `facilitat*` = `\bfacilitat\w*\b`
  - phrase `assist/assisted/assists/assisting/assistance` = `\b(?:assist|assisted|assists|assisting|assistance)\b`
  - phrase `aid/aided/aids` = `\b(?:aid|aided|aids)\b`
  - phrase `handle/handled/handles/handling` = `\b(?:handle|handled|handles|handling)\b`

## Stages of the method

### Stage 1: line-by-line coding

Id `stage_1`; status active.

**Reported if:** The paper describes coding the findings line by line, or free codes.

**Not if:** The paper only says the data were "coded", with no sign of line-by-line or free coding.

**What the tool counts** (dimension `stages`, item `Stage 1: line-by-line coding`):

- Matches (case ignored), any of:
  - `\bline[\s\-‐‑–]*by[\s\-‐‑–]*line\b` (a regex, not a phrase: PDF text may lose one separator ("lineby-line"))
  - phrase `free code/codes/coded/coding` = `\bfree[\s\-\u2010\u2011\u2013]+(?:code|codes|coded|coding)\b`
  - phrase `initial line code/codes/coding` = `\binitial[\s\-\u2010\u2011\u2013]+line[\s\-\u2010\u2011\u2013]+(?:code|codes|coding)\b`
  - phrase `code/coded/coding each line` = `\b(?:code|coded|coding)[\s\-\u2010\u2011\u2013]+each[\s\-\u2010\u2011\u2013]+line\b`
  - phrase `examin*/read*/inspect* each line` = `\b(?:examin\w*|read\w*|inspect\w*)[\s\-\u2010\u2011\u2013]+each[\s\-\u2010\u2011\u2013]+line\b` ("examined each line", "open codes"; only the noun "open codes": "open coding" alone was coded no)
  - phrase `open codes` = `\bopen[\s\-\u2010\u2011\u2013]+codes\b`
  - phrase `coding of [the] text` = `\bcoding[\s\-\u2010\u2011\u2013]+of(?:[\s\-\u2010\u2011\u2013]+the)?[\s\-\u2010\u2011\u2013]+text\b` ("the coding of text", "each line of text ... was coded")
  - phrase `each line of [the] text` = `\beach[\s\-\u2010\u2011\u2013]+line[\s\-\u2010\u2011\u2013]+of(?:[\s\-\u2010\u2011\u2013]+the)?[\s\-\u2010\u2011\u2013]+text\b`
- Also a numbered stage, if the sentence has a word of `ordinal_context` and none of `ordinal_unless` (see General rules), any of:
  - `\b(stage|step|phase)\s*(1|one|i)\b`
  - `\bfirst\s+(stage|step|phase)\b`

### Stage 2: descriptive themes

Id `stage_2`; status active.

**Reported if:** The paper describes grouping codes into descriptive themes.

**Not if:** The paper only says themes were developed, without the descriptive stage.

**What the tool counts** (dimension `stages`, item `Stage 2: descriptive themes`):

- Matches (case ignored), any of:
  - `\bdescriptive[\u2018\u2019\u201C\u201D"']?\s+(and\s+(\w+\s+)?[\u2018\u2019\u201C\u201D"']?analytic(al)?[\u2018\u2019\u201C\u201D"']?\s+)?(sub-?)?(themes?|categor(y|ies))\b` (quotes allowed ("'descriptive' themes"), and "descriptive and analytical themes" ("descriptive and draft analytical themes", "descriptive sub-themes"))
  - `\b(group|cluster)(ing|ed|s)?\s+(the\s+)?([\w-]+\s+)?codes\s+(\(n\s*=\s*\d+\)\s+)?(in)?to\b` ("grouping the descriptive codes into organising codes")
  - phrase `grouping/grouped [the] free codes` = `\b(?:grouping|grouped)(?:[\s\-\u2010\u2011\u2013]+the)?[\s\-\u2010\u2011\u2013]+free[\s\-\u2010\u2011\u2013]+codes\b`
  - phrase `free codes were/was [then] grouped` = `\bfree[\s\-\u2010\u2011\u2013]+codes[\s\-\u2010\u2011\u2013]+(?:were|was)(?:[\s\-\u2010\u2011\u2013]+then)?[\s\-\u2010\u2011\u2013]+grouped\b`
  - phrase `codes were/was [then] grouped/clustered [together] into` = `\bcodes[\s\-\u2010\u2011\u2013]+(?:were|was)(?:[\s\-\u2010\u2011\u2013]+then)?[\s\-\u2010\u2011\u2013]+(?:grouped|clustered)(?:[\s\-\u2010\u2011\u2013]+together)?[\s\-\u2010\u2011\u2013]+into\b` ("initial codes were clustered into categories")
- Also a numbered stage, if the sentence has a word of `ordinal_context` and none of `ordinal_unless` (see General rules), any of:
  - `\b(stage|step|phase)\s*(2|two|ii)\b`
  - `\bsecond\s+(stage|step|phase)\b`

### Stage 3: analytical themes

Id `stage_3`; status active.

**Reported if:** The paper describes developing analytical themes that go beyond the included studies. "Interpretive themes" count, and so does a description of the method's steps that includes this stage, even if written in general terms with a citation ("this involves ... going beyond the original studies").

**Not if:** The paper only lists themes in the results.

**What the tool counts** (dimension `stages`, item `Stage 3: analytical themes`):

- Matches (case ignored), any of:
  - `\b(analytic(al)?|interpret(ive|ative))[\u2018\u2019\u201C\u201D"']?\s+([\w-]+\s+)?(sub-?)?themes?\b` ("interpretive themes" count one word between ("analytical overarching themes"))
  - `\b(go|goes|going|went|gone)[\u2018\u2019\u201C\u201D"']?\s+[\u2018\u2019\u201C\u201D"']?beyond[\u2018\u2019\u201C\u201D"']?\s+(the\s+)?([\w-]+\s+){0,3}(studies|data|findings|themes|interpretations|content)\b` ("go beyond" in quotation marks, and beyond the data, findings, themes or interpretations, not only the studies)
  - phrase `higher order/level ...1 theme/themes` = `\bhigher[\s\-\u2010\u2011\u2013]+(?:order|level)(?:[\s\-\u2010\u2011\u2013]+[^\s\-\u2010\u2011\u2013.;]+){0,1}?[\s\-\u2010\u2011\u2013]+(?:theme|themes)\b`
- Also a numbered stage, if the sentence has a word of `ordinal_context` and none of `ordinal_unless` (see General rules), any of:
  - `\b(stage|step|phase)\s*(3|three|iii)\b`
  - `\bthird\s+(stage|step|phase)\b`

## Stages in the original words (strict)

### Stage 1 in the original words: line-by-line coding

Id `stage_1_term`; status active.

**Reported if:** The Methods use the words "line-by-line coding" (with hyphens or spaces) or "coded line by line" (nothing between "coded" and "line"), in any case, also when describing the method in general terms.

**Not if:** Other wording only: "free codes", "coded the data line by line", "each line was coded", "line-by-line codes".

**What the tool counts** (dimension `stage_terms`, item `Term: line-by-line coding`):

Entry:

- Matches (case ignored):
  - Any of ("line-by-line coding" or "coded line by line", nothing between):
    - `\bline[\s\-‐‑–—]*by[\s\-‐‑–—]*line[\s\-‐‑–—]+coding\b`
    - `\bcoded[\s\-‐‑–—]+line[\s\-‐‑–—]*by[\s\-‐‑–—]*line\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Stage 2 in the original words: descriptive themes

Id `stage_2_term`; status active.

**Reported if:** The Methods use the words "descriptive themes" (or "descriptive theme"), in any case, also when describing the method in general terms; also "descriptive and analytical themes", and with quotes ("'descriptive' themes").

**Not if:** Other wording only ("themes that describe", "descriptive codes").

**What the tool counts** (dimension `stage_terms`, item `Term: descriptive themes`):

Entry:

- Matches (case ignored):
  - `\bdescriptive[\u2018\u2019\u201C\u201D"']?\s+(and\s+[\u2018\u2019\u201C\u201D"']?analytic(al)?[\u2018\u2019\u201C\u201D"']?\s+)?themes?\b` (also "descriptive and analytical themes" and in quotes ("'descriptive' themes", "'descriptive' and 'analytical' themes"))
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Stage 3 in the original words: analytical themes

Id `stage_3_term`; status active.

**Reported if:** The Methods use the words "analytical themes" (or "analytical theme"), in any case, also when describing the method in general terms.

**Not if:** Other wording only: "analytic themes", "interpretive themes", "third-order constructs", "going beyond the primary studies".

**What the tool counts** (dimension `stage_terms`, item `Term: analytical themes`):

Entry:

- Matches (case ignored):
  - `\banalytical\s+themes?\b` (not "analytic themes" (counted by Stage 3 only))
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Reporting guidelines

### ENTREQ reporting guideline

Id `guideline_entreq`; status active.

**Reported if:** The paper says it followed or reported according to ENTREQ; or an ENTREQ checklist is given as a supplementary file.

**What the tool counts** (dimension `guidelines`, item `ENTREQ`):

Entry: the name written in full. Not by citation number: the ENTREQ paper is also cited for other things (quality, metasynthesis)

- Matches (case ignored):
  - phrase `ENTREQ` = `\bENTREQ\b`
  - phrase `Enhance/Enhancing/Enhanced Transparency in/of [the] Reporting [of] [the] Synthesis of Qualitative Research` = `\b(?:Enhance|Enhancing|Enhanced)[\s\-\u2010\u2011\u2013]+Transparency[\s\-\u2010\u2011\u2013]+(?:in|of)(?:[\s\-\u2010\u2011\u2013]+the)?[\s\-\u2010\u2011\u2013]+Reporting(?:[\s\-\u2010\u2011\u2013]+of)?(?:[\s\-\u2010\u2011\u2013]+the)?[\s\-\u2010\u2011\u2013]+Synthesis[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+Qualitative[\s\-\u2010\u2011\u2013]+Research\b`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - Any of (In a supplementary file, ENTREQ counts only when the file is the ENTREQ checklist: its title at the start of the sentence ("S1 Table - ENTREQ Checklist", "ENTREQ statement.", "S2 Table. Enhancing transparency in reporting the synthesis of qualitative research checklist", "Reporting according to the 'Enhancing transparency ... (ENTREQ)' statement"). Not a protocol's "will be reported in accordance with ENTREQ", nor the ENTREQ paper in a reference list ("Enhancing the transparency ...: the ENTREQ statement.").):
    - `^\W*(S\d+\s+)?((Supplementary|Additional|Online)\s+)?((Table|File|Appendix|Material)\s*S?\d*\s*[.:\u2013-]?\s*)?(the\s+)?(ENTREQ\b[^.]{0,80}?\b(checklist|statement)\b|Enhanc\w*\s+(the\s+)?transparency\s+(in|of)\s+(the\s+)?reporting[^.]{0,80}?\bchecklist\b)`
    - `^\W*Reporting\s+according\s+to\s+the\b[^.]{0,40}(ENTREQ|Enhanc\w*\s+transparency)`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### PRISMA named or cited

Id `guideline_prisma`; status active.

**Reported if:** The methods name PRISMA (the statement, checklist, flow diagram, or a variant such as PRISMA-P or PRISMA-ScR) or cite it by name or number; or a PRISMA checklist or PRISMA flow diagram is given as a supplementary file.

**Not if:** PRISMA only in the abstract, discussion or the figure itself with no mention in the methods text (but a flow diagram cited from the methods counts, and one given as a supplementary file).

**What the tool counts** (dimension `guidelines`, item `PRISMA`):

Entry: PRISMA named (flow diagram, checklist, PRISMA-P / -ScR) or cited (some reviews cite only PRISMA)

- Matches (case ignored):
  - Any of (final \b ("prismatic"); not PRISMA named only by analogy, nor a PICO(S) framework cited to a PRISMA paper):
    - `\bPRISMA(-\w+)?\b`
    - `\bPreferred\s+Reporting\s+Items\s+for\s+Systematic\s+Reviews?\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - Any of:
    - `\bPRISMA`
    - `\bPreferred\s+reporting\s+items\s+for\s+systematic\s+review`
- Not counted when the sentence has:
  - Any of:
    - `\banalogous\s+to\b`
    - `\bPICOS?\s+(framework|format|criteria|tool|model)\b(?![^.;]*\bPRISMA\b)`
- In a supplementary file, counts for the item (items with `supplements: true`) only when the sentence has:
  - Any of (In a supplementary file, PRISMA counts only when the file is a PRISMA checklist or flow diagram: a title or caption that starts the sentence ("S1 Table. PRISMA 2009 Checklist", "Figure S1 PRISMA diagram of study flow", "PRISMA standards checklist"), or the source line printed under the checklist ("From: Moher D, Liberati A, ..."; PRISMA 2020: "From: Page MJ, ..."). Not a pointer to the paper's own figure ("presented in PRISMA chart (See Figure 1)", "See Figure 1 Prisma Flowchart"), nor PRISMA named in a table of the included studies or a reference list.):
    - `^\W*(S\d+\s+)?((Supplementary|Additional|Online)\s+)?((Table|File|Appendix|Figure|Fig\.?|Material)\s*S?\d*\s*[.:\u2013-]?\s*)?((A|The)\s+)?PRISMA([\s-]\w+){0,3}?\s+(checklist|flow\s*(diagram|chart)|flowchart|diagram)\b`
    - `^\W*From:\s+(Moher\s+D|Page\s+MJ)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Outputs of the analysis

### Codebook or coding framework

Id `output_codebook`; status active.

**Reported if:** The paper says a codebook, coding tree or coding framework was made or used.

**What the tool counts** (dimension `outputs`, item `Codebook / Coding tree`):

Entry: "bank of codes", "coding dictionary / list / system / structure", "list of codes" ("thematic framework" was tried: false hits in the 2010-2015 papers); not in inclusion criteria ("studies which solely used coding frameworks")

- Matches (case ignored):
  - Any of:
    - `\bcode[\s-]?books?\b`
    - `\bcoding\s+(trees?|frameworks?|frames?|matrix|matrices|schemes?|manuals?|dictionar(y|ies)|lists?|systems?|structures?)\b`
    - `\b(hierarchical\s+)?tree\s+(structures?|forms?)\b`
    - `\bbank[\u201C\u201D"']?\s+of\s+codes\b`
    - `\bcode\s+banks?\b`
    - `\blists?\s+of\s+codes\b`
- Not counted when the sentence has:
  - `\b(excluded|included)\s+(studies|papers|articles)\s+(which|that)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Thematic map or model

Id `output_thematic_map`; status active.

**Reported if:** The paper says a thematic map, network, conceptual model or another diagram or model of how the themes relate was made by the review (e.g. "diagramming was used to explore links between themes", a "rich picture", "analytic themes were developed to build a model", a figure of themes with linking arrows) (items 0.5.5).

**Not if:** A figure of the search results (PRISMA flow diagram) only, or a model taken from elsewhere (an existing framework or theory) and not built by the review.

**What the tool counts** (dimension `outputs`, item `Thematic map / Model`):

Entry: Diagrams of the themes, "rich picture", "build/develop a ... model". Not a flow diagram (PRISMA); "model" alone is too common. "thematic schema", "thematic mapping", "visualise the themes"; not a PRISMA flow diagram caption

- Matches (case ignored):
  - Any of:
    - `\bthematic\s+(maps?|mapping|networks?|schemas?|schemata)\b`
    - `\bvisuali[sz](e|ed|es|ing|ation)\s+(of\s+)?(the\s+)?([\w-]+\s+){0,2}(themes|relationships|links)\b`
    - `\bconceptual\s+(models?|maps?)\b`
    - `\bconcept\s+map(s|ping)?\b`
    - `\b(?<!flow\s)(?<!flow-)(?<!PRISMA\s)diagram(s|med|ming|matic|matical|matically)?\b`
    - `\brich\s+pictures?\b`
    - `\bmodels?\s+structures?\b`
    - `\b(build|builds|built|building|develop|develops|developed|developing|construct|constructs|constructed|constructing|create|creates|created|creating)\s+(a|an|the|our)\s+([\w-]+\s+){0,2}models?\b`
- Not counted when the sentence has:
  - Any of:
    - `\bPRISMA\b`
    - `\bPreferred\s+Reporting\s+Items\b`
    - `\bflow\s*(chart|diagram)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Confidence in the findings

### GRADE-CERQual (confidence in the findings)

Id `confidence_cerqual`; status active.

**Reported if:** The paper says confidence in the review findings was assessed with GRADE-CERQual (or CERQual).

**Not if:** CERQual is named only as something not done, or only in the discussion.

**What the tool counts** (dimension `assessments`, item `GRADE-CERQual`):

Entry: Confidence in the findings of the synthesis

- Matches (case ignored):
  - phrase `[GRADE] CERQual` = `\b(?:GRADE[\s\-\u2010\u2011\u2013]+)?CERQual\b`
  - phrase `GRADECERQual` = `\bGRADECERQual\b`
  - phrase `Confidence in the Evidence from Reviews of Qualitative research` = `\bConfidence[\s\-\u2010\u2011\u2013]+in[\s\-\u2010\u2011\u2013]+the[\s\-\u2010\u2011\u2013]+Evidence[\s\-\u2010\u2011\u2013]+from[\s\-\u2010\u2011\u2013]+Reviews[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+Qualitative[\s\-\u2010\u2011\u2013]+research\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Flags

### Meta-ethnography terms used

Id `flag_meta_ethnography_terms`; status active.

**Reported if:** The methods use terms from meta-ethnography (first-, second- or third-order constructs, reciprocal translation, line of argument). First / second-order constructs count.

**Not if:** "First / second order themes": these are thematic synthesis words (probably misused), not meta-ethnography terms (definition d, items 0.7.0).

**What the tool counts** (dimension `flags`, item `Meta-ethnography terms used`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\b(first|second|third)[\s-]order[\u2018\u2019\u201C\u201D"']?\s+(constructs?|interpretations?|concepts?)\b`
    - `\breciprocal\s+translation\b`
    - `\blines?[\s-]of[\s-]argument\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Registration

### Protocol registered or published

Id `registration`; status active.

**Reported if:** The paper says the review protocol was registered (PROSPERO, a CRD42 number, OSF, INPLASY, Research Registry, or another registry) or published.

**Not if:** Registration only in the abstract or the back matter (record no, outside_methods yes); a protocol that is only mentioned as planned to be written.

**What the tool counts** (dimension `registration`):

Any entry of the dimension (see `registration` under Other dimensions): PROSPERO, OSF, Other registry, Registered or published protocol.

## Quality appraisal

### Quality appraisal checklist or criteria named

Id `appraisal_tool_named`; status active.

**Reported if:** The paper names, or cites, the checklist or criteria used to appraise the included studies (e.g. CASP, JBI, MMAT, COREQ or SRQR used for appraisal, Hawker et al., Kmet et al., Wallace et al., NICE checklist, EPPI-Centre criteria, Spencer et al., Walsh & Downe, Dixon-Woods et al.). Write the names in evidence_note.

**Not if:** Appraisal said to be done with no checklist or criteria named; criteria made by the reviewers with no source; COREQ or SRQR named only as the reporting guideline of this review; GRADE-CERQual (see confidence_cerqual).

**What the tool counts** (dimension `appraisal_tools`):

Any entry of the dimension (see `appraisal_tools` under Other dimensions): CASP, JBI, MMAT, COREQ, SRQR, Hawker et al., Kmet et al. (QualSyst), Wallace et al., NICE checklist, EPPI-Centre criteria, Spencer et al. (Quality in qualitative evaluation), Walsh & Downe, Weight of Evidence (Gough), Mays & Pope, Other cited criteria, Long et al. (HCPRDU), Letts et al., GATE, EPHPP, Malterud, QuaRT, RAMESES, Parry & Land, Cochrane checklist or tool, AMSTAR, Newcastle-Ottawa Scale, Newcastle-Ottawa Scale, QATSDD, Dixon-Woods et al. prompts.

### Studies excluded on quality

Id `appraisal_excluded`; status active.

**Reported if:** The paper says studies were excluded because of their quality or rigour (after appraisal).

**Not if:** Exclusion for other reasons; a plan to exclude that the paper says was not used.

**What the tool counts** (dimension `appraisal_use`, item `Excluded on quality`):

Entry 1 of 2: "rated low ... excluded", "included if ... of sufficient quality", "the quality", "as a result of"; not when the sentence says excluding was difficult or not agreed

- Matches (case ignored):
  - Any of:
    - `\b(excluded|excluding|exclude|removed|rejected)\b[^.;]{0,60}?\b(on\s+the\s+(basis|grounds)\s+of|based\s+(up)?on|because\s+of|due\s+to|as\s+a\s+result\s+of|according\s+to|for)\s+(the\s+|their\s+|its\s+|methodological\s+|poor\s+|low\s+|insufficient\s+|study\s+)*(quality|rigou?r|apprais\w*|validity\s+assessment)\b`
    - `\b(low|poor)[\s-]+quality\b[^.;]{0,60}?\b(were|was)\s+(\w+\s+)?(excluded|removed|rejected)\b`
    - `\bexclud\w*\b[^.;]{0,60}?\b(if|when|where)\b[^.;]{0,40}?\b(rated|scored|judged|assessed|deemed|graded)\s+(as\s+)?(low|poor|weak|inadequate|insufficient)\b`
    - `\b(included|include)\b[^.]{0,250}?\b(deemed|judged|rated|assessed)\s+(to\s+be\s+)?(of\s+)?(sufficient|adequate|high|acceptable)\s+quality\b`
    - `\b(low|poor|weak)\b[^.;]{0,40}?\b(scores?|ratings?|rated|quality)\b[^.;]{0,40}?\b(were|was)\s+(\w+\s+)?(excluded|removed|rejected)\b`
    - `\bexcluded\s+(following|after)\b[^.;]{0,30}?\b(apprais\w*|quality\s+assessment|CASP)`
    - `\bexclud\w*\b[^.;]{0,80}?\bquality\s+(rating|score|grade)`
    - `\bexclud\w*\b[^.;]{0,80}?\b(appraised|assessed|judged|rated)\s+as\s+(having\s+)?(serious|major|significant|fatal|low|poor)`
- Not counted when the sentence has:
  - Any of (not background ("the appropriateness of excluding ... has been questioned")):
    - `\bdifficult\b`
    - `\bnot\s+possible\b`
    - `\bno\s+consensus\b`
    - `\bnot\s+appropriate\b`
    - `\berr\s+on\s+the\s+side\s+of\s+inclusion\b`
    - `\bquestioned\b`
    - `\bdebated\b`
    - `\bcontrovers\w*\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

Entry 2 of 2: "only moderate-to-high quality studies were included", cut-off scores, "scored lower than 50% ... excluded", "only included articles scoring 4 or higher". Only near an appraisal word (sentence, sentences around it, or heading).

- Matches (case ignored):
  - Any of:
    - `\bonly\s+(the\s+)?([\w-]+[\s-]+){0,4}quality\s+(studies|papers|articles|reports)\s+(were|was|would\s+be)\s+included\b`
    - `\bonly\s+(from\s+)?(the\s+)?(studies|papers|articles)\s+(with|of)\s+(sufficient|adequate|high|acceptable)\b[^.;]{0,40}?\bquality\b`
    - `\bcut-?off\s+(score|point|value)s?\b[^.;]{0,100}?\b(excluded|only\b[^.;]{0,40}?\bincluded)`
    - `\bfail(ed|ing)?\s+to\s+meet\b[^.;]{0,40}?\b(cut-?off|threshold)`
    - `\b(scor(ed|ing)|rated)\s+(lower|less|below)\s+(than\s+)?\b[^.;]{0,60}?\bexclud\w*`
    - `\bonly\s+(included|include)\s+([\w-]+\s+){0,2}(studies|papers|articles)\s+(scoring|that\s+scored|rated)\b`
    - `\b(from|on)\s+(the\s+)?(studies|papers|articles)\s+(with|of)\s+(sufficient|adequate|high|acceptable)\b[^.;]{0,30}?\bquality\s+only\b`
- Not counted when the sentence has:
  - Any of:
    - `\bquestioned\b`
    - `\bdebated\b`
    - `\bcontrovers\w*\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\bquality\b`
    - `\bapprais\w*\b`
    - `\brigou?r\b`
    - `\bCASP\b`
    - `\bchecklists?\b`
    - `\bscor(e|es|ed|ing)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Studies not excluded on quality

Id `appraisal_not_excluded`; status active.

**Reported if:** The paper says no studies were excluded on quality, or that the appraisal was not used to exclude studies.

**Not if:** The paper says nothing about using the appraisal (record no; the map counts 'description only' as neither of the two).

**What the tool counts** (dimension `appraisal_use`, item `Not excluded on quality`):

Entry 1 of 2: "No studies were excluded on the basis of quality": the negation is part of the item, so it is not checked

- Matches (case ignored):
  - Any of:
    - `\b(no|none\s+of\s+the|not)\b[^.;]{0,40}?\b(excluded|exclude|excluding|removed)\b[^.;]{0,60}?\b(on\s+(the\s+)?(basis|grounds)\s+of|based\s+(up)?on|because\s+of|due\s+to|as\s+a\s+result\s+of|according\s+to|for)\s+(the\s+|their\s+|its\s+|this\s+)?([\w-]+\s+){0,2}(quality|rigou?r|apprais\w*|assessment|evaluation)\b`
    - `\b(quality|apprais\w*|assessment)\b[^.;]{0,60}?\bnot\s+(be\s+)?(used\s+)?(to\s+)?exclud\w*`
    - `\b(difficult|not\s+possible|no\s+consensus|not\s+appropriate)\b[^.;]{0,60}?\bexclud\w*[^.;]{0,60}?\b(quality|rigou?r)\b`
    - `\berr\s+on\s+the\s+side\s+of\s+inclusion\b`
    - `\bnot\s+(as\s+a\s+means\s+of|in\s+order\s+to|to|for)\s+exclud\w*`
    - `\brather\s+than\s+(to\s+)?exclud\w*`
- Negation: not checked (the negation is part of the item).

Entry 2 of 2: "all studies were included (regardless of quality)", "no articles were excluded on quality", "not based on the CASP score", "not used to discard", "weaker studies were still included". Only near an appraisal word.

- Matches (case ignored):
  - Any of:
    - `\b(all|every)\s+(of\s+the\s+)?([\w-]+\s+){0,2}(studies|study|papers?|articles?|findings|reports)\b[^.;]{0,40}?\b(were|was|would\s+be)\s+(\w+\s+)?(included|retained|kept)\b`
    - `\binclude[ds]?\s+all\s+(of\s+)?(the\s+)?([\w-]+\s+){0,2}(studies|papers|articles|findings)\b`
    - `\b(no|none\s+of\s+the|not\s+any)\s+([\w-]+\s+){0,2}(studies|study|papers?|articles?)\s+(with\s+[\w\s]{0,20}?)?(were|was)\s+(\w+\s+)?(excluded|removed|discarded|rejected)\b`
    - `\b(regardless|irrespective)\s+of\s+(their\s+|the\s+|study\s+|methodological\s+)?quality\b`
    - `\bnot\s+(be\s+)?used\s+to\s+(exclude|discard|remove|reject)\b`
    - `\bnot\s+(use|used)\s+(\w+\s+){0,3}(for|as\s+a\s+(basis|criterion)\s+for)\s+(the\s+)?exclu\w*`
    - `\b(did|do|does)\s+not\s+(want\s+to\s+|wish\s+to\s+)?exclude\b`
    - `\b(weaker|lower[\s-]quality|poor(er)?[\s-]quality|low[\s-]quality)\s+([\w-]+\s+)?(studies|papers|articles)\s+(were|was)\s+(still\s+|also\s+)?included\b`
    - `\bnot\s+excluded\b[^.;]{0,40}?\b(based\s+on|on\s+the\s+basis\s+of|because\s+of)\s+(the\s+|their\s+)?([\w-]+\s+){0,2}(scores?|ratings?|quality)\b`
    - `\b(no|none\s+of\s+the|not)\b[^.;]{0,40}?\bexcluded\s+on\s+quality\b`
    - `\bno\s+(quality\s+)?(threshold|cut-?off)\s+(score\s+)?(was|were)\s+(implemented|applied|used|set)\b`
    - `\ball\s+(the\s+)?([\w-]+\s+)?(studies|papers|articles)\s+(were|was)\s+(deemed\s+|judged\s+|considered\s+|found\s+)?(to\s+be\s+)?of\s+(sufficient|adequate|acceptable|good)\s+quality\b`
- Not counted when the sentence has:
  - `\bonly\s+(included|include)\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\bquality\b`
    - `\bapprais\w*\b`
    - `\brigou?r\b`
    - `\bCASP\b`
    - `\bchecklists?\b`
    - `\bscor(e|es|ed|ing)\b`
- Negation: not checked (the negation is part of the item).

### Sensitivity analysis on quality

Id `appraisal_sensitivity`; status active.

**Reported if:** The paper says the synthesis was checked with and without lower-quality studies (a sensitivity analysis on quality), or that quality was used to weight the contribution of studies to the synthesis (say which in the comment).

**Not if:** A sensitivity analysis of a quantitative meta-analysis only.

**What the tool counts** (dimension `appraisal_use`, item `Sensitivity analysis`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bsensitivity\s+analys[ie]s\b`
    - `\b(influence|impact|contribution)\b[^.;]{0,60}?\b(low(er|est)?|poor(er|est)?|weak(er|est)?)[\s-]+quality\b`
    - `\b(impact|influence|effect)\s+of\s+(the\s+)?(study\s+|methodological\s+)?quality\s+on\b`
    - `\brelative\s+contribution\b[^.;]{0,120}?\b(low(er|est)?|poor(er|est)?|weak(er|est)?)[\s-]+quality\b`
    - `\b(low(er|est)?|poor(er|est)?|weak(er|est)?|high(er|est)?)[\s-]+quality\b[^.;]{0,60}?\b(less|more|greater|lower)\s+weight\b`
    - `\b(less|more|greater|lower)\s+weight\b[^.;]{0,80}?\bquality\b`
    - `\bcautio\w+\b[^.;]{0,80}?\b(low(er|est)?|poor(er|est)?|weak(er|est)?)[\s-]+quality\b`
    - `\b(revisited|re-?introduced|added\s+back)\b[^.;]{0,60}?\b(after|following)\b[^.;]{0,40}?\b(high(er)?|better)[\s-]+quality\b`
    - `\bless\s+emphasis\b[^.;]{0,80}?\b(rigou?r|quality)\b`
    - `\b(explor|examin|assess|check)(ed|ing)\s+whether\b[^.;]{0,80}?\b(depend\w*|rel(y|ied|ies))\b[^.;]{0,50}?\bon\b[^.;]{0,60}?\b(low[\s-]quality|poor(ly)?|inadequately|weak)`
- Not counted when the sentence has:
  - Any of (also weighting, influence or contribution of lower-quality studies (0.10.2); not a quantitative or economic analysis):
    - `\bcost\b`
    - `\bcosts\b`
    - `\beconomic\b`
    - `\bmeta-?analys\w*\b`
    - `\bpooled\b`
    - `\beffect\s+sizes?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Other methods named or cited

### Cites Braun & Clarke

Id `other_braun_clarke`; status active.

**Reported if:** The methods cite Braun & Clarke (thematic analysis: 2006 or later works), by name or number.

**Not if:** Cited only in the introduction or discussion.

**What the tool counts** (dimension `other_methods`, item `Braun & Clarke`):

Entry: a method named in a list of study designs or search terms (3 or more of these words) is not a method of the review; nor a method named only as rejected (definition c)

- Matches (case ignored):
  - phrase `Braun and/& Clarke` = `\bBraun[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Clarke\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - Any of:
    - `\bUsing\s+thematic\s+analysis\s+in\s+psychology`
    - `\bReflecting\s+on\s+reflexive\s+thematic\s+analysis`
    - `\bOne\s+size\s+fits\s+all\?\s+What\s+counts\s+as\s+quality\s+practice`
    - `\bSuccessful\s+qualitative\s+research:\s+a\s+practical\s+guide`
    - `\bThematic\s+analysis:\s+a\s+practical\s+guide`
    - `\bTo\s+saturate\s+or\s+not\s+to\s+saturate`
- Not counted in a list that names 3 or more of:
  - Any of:
    - `\bphenomenolog\w*\b`
    - `\b(?<!meta-)(?<!meta)ethnograph\w*\b`
    - `\bgrounded\s+theory\b`
    - `\bcontent\s+analys[ie]s\b`
    - `\bthematic\s+analys[ie]s\b`
    - `\bnarrative\s+(analys[ie]s|inquiry)\b`
    - `\bdiscourse\s+analys[ie]s\b`
    - `\bcase\s+stud(y|ies)\b`
    - `\baction\s+research\b`
    - `\binterviews?\b`
    - `\bfocus\s+groups?\b`
    - `\bobservation\w*\b`
    - `\bqualitative\s+(research|methods?|description|descriptive)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Names meta-ethnography or cites Noblit & Hare

Id `other_meta_ethnography`; status active.

**Reported if:** The methods name meta-ethnography or cite Noblit & Hare (1988), for any purpose (method used, borrowed from, or compared with). The terms (third-order constructs and so on) are flag_meta_ethnography_terms.

**Not if:** Only in the introduction or discussion; included studies that were meta-ethnographies (e.g. in a table of studies); named only as a method that was not chosen ("meta-ethnography was unsuitable"; definition c, items 0.7.0).

**What the tool counts** (dimension `other_methods`, item `Meta-ethnography`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bmeta-?ethnograph\w*\b`
    - `\bNoblit\s+(and|&)\s+Hare\b`
    - `\bNoblit\b[^.;()]{0,25}?\b1988\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bMeta-?ethnography:\s+synthesi[sz]ing\s+qualitative\s+studies`
- Not counted when the sentence has:
  - Any of:
    - `\bunsuitable\b`
    - `\bnot\s+suitable\b`
    - `\binappropriate\b`
    - `\bnot\s+appropriate\b`
    - `\brejected\b`
    - `\bwas\s+not\s+chosen\b`
- Not counted in a list that names 3 or more of:
  - Any of:
    - `\bphenomenolog\w*\b`
    - `\b(?<!meta-)(?<!meta)ethnograph\w*\b`
    - `\bgrounded\s+theory\b`
    - `\bcontent\s+analys[ie]s\b`
    - `\bthematic\s+analys[ie]s\b`
    - `\bnarrative\s+(analys[ie]s|inquiry)\b`
    - `\bdiscourse\s+analys[ie]s\b`
    - `\bcase\s+stud(y|ies)\b`
    - `\baction\s+research\b`
    - `\binterviews?\b`
    - `\bfocus\s+groups?\b`
    - `\bobservation\w*\b`
    - `\bqualitative\s+(research|methods?|description|descriptive)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Names framework synthesis or analysis (incl. best fit)

Id `other_framework`; status active.

**Reported if:** The methods name framework synthesis, best fit framework synthesis, framework analysis / method / approach, or cite their sources (Carroll et al.; Oliver, Brunton et al.; Ritchie & Spencer; Gale et al.).

**Not if:** A conceptual or theoretical framework used without naming the framework method.

**What the tool counts** (dimension `other_methods`, item `Framework synthesis / analysis`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bbest[\s-]+fit\s+framework\b`
    - `\bframework\s+(synthes[ie]s|analys[ie]s|methods?|approach(es)?)\b`
    - `\bRitchie\s+(and|&)\s+(Spencer|Lewis)\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - Any of:
    - `\bbest\s+fit\W{0,2}\s+framework\s+synthesis`
    - `\bInnovations\s+in\s+framework\s+synthesis`
    - `\bQualitative\s+data\s+analysis\s+for\s+applied\s+policy\s+research`
    - `\bUsing\s+the\s+framework\s+method\s+for\s+the\s+analysis`
- Not counted in a list that names 3 or more of:
  - Any of:
    - `\bphenomenolog\w*\b`
    - `\b(?<!meta-)(?<!meta)ethnograph\w*\b`
    - `\bgrounded\s+theory\b`
    - `\bcontent\s+analys[ie]s\b`
    - `\bthematic\s+analys[ie]s\b`
    - `\bnarrative\s+(analys[ie]s|inquiry)\b`
    - `\bdiscourse\s+analys[ie]s\b`
    - `\bcase\s+stud(y|ies)\b`
    - `\baction\s+research\b`
    - `\binterviews?\b`
    - `\bfocus\s+groups?\b`
    - `\bobservation\w*\b`
    - `\bqualitative\s+(research|methods?|description|descriptive)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Names meta-aggregation (JBI)

Id `other_meta_aggregation`; status active.

**Reported if:** The methods name meta-aggregation (meta-aggregative approach) or cite its JBI guidance (Hannes & Lockwood; Lockwood et al.).

**Not if:** JBI named only as the appraisal checklist (that is appraisal_tool_named).

**What the tool counts** (dimension `other_methods`, item `Meta-aggregation`):

Entry:

- Matches (case ignored):
  - phrase `metaaggregat*` = `\bmetaaggregat\w*\b`
  - phrase `meta aggregat*` = `\bmeta[\s\-\u2010\u2011\u2013]+aggregat\w*\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - Any of:
    - `\bmeta-?aggregat\w*`
    - `\bQualitative\s+research\s+synthesis:\s+methodological\s+guidance`
- Not counted when the sentence has:
  - `^(?!.*\bmeta-?aggregat).*\b(apprais\w*|checklists?|critical\s+assessment|quality\s+(assessment|of\s+(the\s+)?(included\s+)?(studies|articles|papers))|data\s+extraction|PICo)\b` (not a citation of the JBI guidance for the appraisal checklist, data extraction or PICo, unless the sentence names meta-aggregation (items_ts.yaml not_if))
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Names critical interpretive synthesis

Id `other_cis`; status active.

**Reported if:** The methods name critical interpretive synthesis or cite its source paper, Dixon-Woods et al. 2006 (BMC Medical Research Methodology, "Conducting a critical interpretive synthesis of the literature on access to healthcare by vulnerable groups"), for any purpose.

**Not if:** Other papers by Dixon-Woods et al. (e.g. 2006 Qualitative Research, "How can systematic reviews incorporate qualitative research? A critical perspective"; 2004 appraisal prompts) (items 0.6.1).

**What the tool counts** (dimension `other_methods`, item `Critical interpretive synthesis`):

Entry:

- Matches (case ignored):
  - phrase `critical interpretive synthesis` = `\bcritical[\s\-\u2010\u2011\u2013]+interpretive[\s\-\u2010\u2011\u2013]+synthesis\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bcritical\s+interpretive\s+synthesis`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Names narrative synthesis

Id `other_narrative_synthesis`; status active.

**Reported if:** The methods name narrative synthesis or cite Popay et al. (2006), for any part of the review (also the quantitative part of a mixed-methods review: say so in the comment).

**What the tool counts** (dimension `other_methods`, item `Narrative synthesis`):

Entry:

- Matches (case ignored):
  - Any of ("synthesised narratively", "narrative summary / analysis / format" (not "narrative review")):
    - `\bnarrative\s+(synthes[ie]s|summar(y|ies)|analys[ie]s|format)\b`
    - `\bsynthesi[sz]ed\s+narratively\b`
    - `\bnarratively\s+synthesi[sz]ed\b`
    - `\bPopay\s+et\s+al\.?,?\s*\(?\s*(2006|2007)\b`
    - `\bArai\s+et\s+al\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bconduct\s+of\s+narrative\s+synthesis`
- Not counted in a list that names 3 or more of:
  - Any of:
    - `\bphenomenolog\w*\b`
    - `\b(?<!meta-)(?<!meta)ethnograph\w*\b`
    - `\bgrounded\s+theory\b`
    - `\bcontent\s+analys[ie]s\b`
    - `\bthematic\s+analys[ie]s\b`
    - `\bnarrative\s+(analys[ie]s|inquiry)\b`
    - `\bdiscourse\s+analys[ie]s\b`
    - `\bcase\s+stud(y|ies)\b`
    - `\baction\s+research\b`
    - `\binterviews?\b`
    - `\bfocus\s+groups?\b`
    - `\bobservation\w*\b`
    - `\bqualitative\s+(research|methods?|description|descriptive)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Names meta-summary or cites Sandelowski & Barroso

Id `other_meta_summary`; status active.

**Reported if:** The methods name qualitative meta-summary or cite Sandelowski & Barroso (2007, Handbook).

**Not if:** The word metasynthesis used as a general name for qualitative synthesis.

**What the tool counts** (dimension `other_methods`, item `Meta-synthesis / meta-summary (Sandelowski & Barroso)`):

Entry:

- Matches (case ignored):
  - phrase `metasummar*` = `\bmetasummar\w*\b`
  - phrase `meta summar*` = `\bmeta[\s\-\u2010\u2011\u2013]+summar\w*\b`
  - phrase `Sandelowski and/& Barroso` = `\bSandelowski[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Barroso\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bHandbook\s+for\s+synthesi[sz]ing\s+qualitative\s+research`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Names content analysis

Id `other_content_analysis`; status active.

**Reported if:** The methods name content analysis (of any kind) or cite Hsieh & Shannon or Elo & Kyngas.

**Not if:** Content analysis done in the included studies.

**What the tool counts** (dimension `other_methods`, item `Content analysis`):

Entry:

- Matches (case ignored):
  - phrase `content analysis/analyses` = `\bcontent[\s\-\u2010\u2011\u2013]+(?:analysis|analyses)\b`
  - phrase `Hsieh and/& Shannon` = `\bHsieh[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Shannon\b`
  - phrase `Elo and/& Kyng*` = `\bElo[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Kyng\w*\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - Any of:
    - `\bThree\s+approaches\s+to\s+qualitative\s+content\s+analysis`
    - `\bThe\s+qualitative\s+content\s+analysis\s+process`
- Not counted in a list that names 3 or more of:
  - Any of:
    - `\bphenomenolog\w*\b`
    - `\b(?<!meta-)(?<!meta)ethnograph\w*\b`
    - `\bgrounded\s+theory\b`
    - `\bcontent\s+analys[ie]s\b`
    - `\bthematic\s+analys[ie]s\b`
    - `\bnarrative\s+(analys[ie]s|inquiry)\b`
    - `\bdiscourse\s+analys[ie]s\b`
    - `\bcase\s+stud(y|ies)\b`
    - `\baction\s+research\b`
    - `\binterviews?\b`
    - `\bfocus\s+groups?\b`
    - `\bobservation\w*\b`
    - `\bqualitative\s+(research|methods?|description|descriptive)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Names grounded theory

Id `other_grounded_theory`; status active.

**Reported if:** The methods name grounded theory or cite its sources (Glaser & Strauss; Strauss & Corbin; Charmaz), for any purpose, as for other_meta_ethnography: also in the lineage of thematic synthesis ("draws on meta-ethnography and grounded theory"; definition b, items 0.7.0).

**Not if:** Grounded theory used in the included studies; constant comparison alone (not named as grounded theory).

**What the tool counts** (dimension `other_methods`, item `Grounded theory`):

Entry:

- Matches (case ignored):
  - phrase `grounded theory` = `\bgrounded[\s\-\u2010\u2011\u2013]+theory\b`
  - phrase `Glaser and/& Strauss` = `\bGlaser[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Strauss\b`
  - phrase `Strauss and/& Corbin` = `\bStrauss[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Corbin\b`
  - phrase `Charmaz` = `\bCharmaz\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - Any of:
    - `\bThe\s+discovery\s+of\s+grounded\s+theory`
    - `\bBasics\s+of\s+qualitative\s+research`
    - `\bConstructing\s+grounded\s+theory`
- Not counted when the sentence has:
  - Any of (not a list of the designs of included studies ("phenomenology, grounded theory, or ethnography"). Definition b: grounded theory named in the lineage of thematic synthesis ("draws on meta-ethnography and grounded theory") counts, so the old rule against "ethnography and grounded theory" is gone; design lists are caught by the list rule; not a method used by the included studies ("two studies used grounded theory")):
    - `(e\.g\.|for\s+instance|for\s+example|such\s+as)[^.;)]{0,80}?grounded\s+theory`
    - `\b(studies|authors)\s+(\w+\s+){0,4}(used|employed|adopted|applied)\s+grounded\s+theory`
- Not counted in a list that names 3 or more of:
  - Any of:
    - `\bphenomenolog\w*\b`
    - `\b(?<!meta-)(?<!meta)ethnograph\w*\b`
    - `\bgrounded\s+theory\b`
    - `\bcontent\s+analys[ie]s\b`
    - `\bthematic\s+analys[ie]s\b`
    - `\bnarrative\s+(analys[ie]s|inquiry)\b`
    - `\bdiscourse\s+analys[ie]s\b`
    - `\bcase\s+stud(y|ies)\b`
    - `\baction\s+research\b`
    - `\binterviews?\b`
    - `\bfocus\s+groups?\b`
    - `\bobservation\w*\b`
    - `\bqualitative\s+(research|methods?|description|descriptive)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## What was synthesised

### Synthesised all results / findings text of the included studies

Id `data_all_findings_text`; status active.

**Reported if:** The methods say that all text (or all data) under the results or findings of the included studies was extracted, coded or synthesised ("all text labelled as results or findings", "the results sections were imported into NVivo", "findings were extracted verbatim").

**Not if:** Only some findings (e.g. those about one topic) without saying that all results text was taken; study characteristics; the review's own results.

**What the tool counts** (dimension `synthesised_data`, item `All results / findings text`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\b(text|data)\s+(labell?ed\s+as|headed|under)\s+(the\s+)?(heading\s+|headings\s+)?[\x27\u2018\u201c"]?(results?|findings)\b`
    - `\b(all|any|whole|entire|full)\b[^.;]{0,40}?\b(text|data|sections?|content|material)\b[^.;]{0,50}?\b(labell?ed|headed|under|in|within|from|reported\s+(in|as))\b[^.;]{0,30}?\b(results?|findings)\b`
    - `\b(results|findings)\s+sections?\b[^.;]{0,80}?\b(extracted|imported|entered|copied|uploaded|coded|transferred)\b`
    - `\b(extracted|imported|entered|copied|uploaded|coded|transferred)\b[^.;]{0,80}?\b(results|findings)\s+sections?\b`
    - `\b(results|findings)\b[^.;]{0,40}?\b(were|was)\s+(\w+\s+){0,3}(extracted|imported|entered|copied|uploaded|transferred)\s+verbatim\b`
    - `\bverbatim\b[^.;]{0,40}?\b(results|findings)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Synthesised participant quotes (first-order data)

Id `data_participant_quotes`; status active.

**Reported if:** The methods say that participants' quotes (first-order data, participants' own words) from the included studies were extracted or synthesised.

**Not if:** Quotes as an inclusion criterion only ("studies had to present quotes"); quotes used only to illustrate the review's own findings.

**What the tool counts** (dimension `synthesised_data`, item `Participant quotes`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\bparticipants?[\x27\u2019]?\s+(quot\w+|own\s+words|voices)\b`
    - `\b(direct|verbatim)\s+(quot\w+|extracts|excerpts|comments)\b`
    - `\bquot(es|ations)\s+(from|of|by)\s+(the\s+)?(study\s+)?participants\b`
    - `\bfirst[- ]order\s+(constructs?|data|interpretations?)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Synthesised the study authors' interpretations (second-order data)

Id `data_author_interpretations`; status active.

**Reported if:** The methods say that the authors' interpretations, observations, themes or concepts in the included studies (second-order data) were extracted or synthesised.

**Not if:** The review authors' own interpretation (third order); "authors" meaning the review team.

**What the tool counts** (dimension `synthesised_data`, item `Authors' interpretations`):

Entry:

- Matches (case ignored):
  - Any of:
    - `\b(study\s+|primary\s+|original\s+)?authors?[\x27\u2019]?\s+(own\s+)?(interpretations?|observations|analys[ie]s|descriptions|themes|concepts|explanations)\b`
    - `\bsecond[- ]order\s+(constructs?|interpretations?|data)\b`
    - `\binterpretations?\s+(of|by)\s+the\s+(study\s+|primary\s+|original\s+)?(authors|researchers)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Checking by several people

### Two or more people did a selection step independently

Id `check_selection_independent`; status active.

**Reported if:** Selection = screening, data extraction and quality appraisal. Two or more people did the step independently or in duplicate ("two reviewers independently screened"), for all or some studies.

**Not if:** Several people are named but the paper does not say they worked independently (record under check_selection_discussed or check_selection_checked if that fits). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

**What the tool counts** (dimension `checking`, item `Independent`, use `selection`):

Entry: "two reviewers independently screened", "in duplicate", "double coded"; not "independent of", "independent studies"

- Matches (case ignored):
  - Any of (not a third independent reviewer who settles disagreements (Third person)):
    - `\bindependently\b`
    - `(?<!third\s)(?<!fourth\s)\bindependent\s+(?!third\b)(reviewers?|researchers?|authors?|raters?|coders?|investigators?|assessors?|team\s+members?|members?|review|reviewing|screening|coding|assessments?|appraisals?|extraction)\b`
    - `\bin\s+(duplicate|parallel)\b`
    - `\b(double|dual)[\s-]+(screen|review|cod|extract|rat|apprais)\w*`
    - `\b(assessed|screened|coded|rated|appraised|reviewed|extracted|read)\s+(\w+\s+){0,3}individually\b`
    - `\bindividually\s+(assessed|screened|coded|rated|appraised|reviewed|extracted|read)\b`
    - `\bblind(ly|ed)?\s+(screen|review|analys|apprais|cod|assess|rat)\w*`
    - `\b(two|three|both|each)\b[^.;]{0,60}?\bseparately\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

Counted when the stage of the row is `selection`:

- Use words (`checking_stages`), any of:
  - `(?<!met\sthe\s)(?<!meet\sthe\s)(?<!meeting\sthe\s)(?<!fulfilled\sthe\s)(?<!fulfilling\sthe\s)\b(inclusion|exclusion)\b` (not "studies that met the inclusion criteria were coded" (as tool_uses))
  - phrase `screen/screens/screened/screening/screenings` = `\b(?:screen|screens|screened|screening|screenings)\b`
  - phrase `title/titles` = `\b(?:title|titles)\b`
  - phrase `abstract/abstracts` = `\b(?:abstract|abstracts)\b`
  - phrase `full text/texts` = `\bfull[\s\-\u2010\u2011\u2013]+(?:text|texts)\b`
  - phrase `fulltext/fulltexts` = `\b(?:fulltext|fulltexts)\b`
  - phrase `eligib*` = `\beligib\w*\b`
  - phrase `select/selected/selection/selecting` = `\b(?:select|selected|selection|selecting)\b`
  - phrase `extract*` = `\bextract\w*\b`
  - phrase `data charting` = `\bdata[\s\-\u2010\u2011\u2013]+charting\b`
  - phrase `apprais*` = `\bapprais\w*\b`
  - phrase `[methodological] quality` = `\b(?:methodological[\s\-\u2010\u2011\u2013]+)?quality\b`
  - phrase `risk of bias` = `\brisk[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+bias\b`
  - phrase `rigor/rigour` = `\b(?:rigor|rigour)\b`
  - phrase `CASP/MMAT/COREQ/checklist/checklists` = `\b(?:CASP|MMAT|COREQ|checklist|checklists)\b`

### One person did a selection step and another checked it

Id `check_selection_checked`; status active.

**Reported if:** Selection = screening, data extraction and quality appraisal. Another person checked, verified, re-applied or audited the work of the first, for all or a sample of studies ("25% were checked by a second reviewer"). Write in the comment whether it was all or a sample.

**Not if:** Two people worked independently and then compared (record under independent). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

**What the tool counts** (dimension `checking`, item `Checked`, use `selection`):

Entry: one person did the step and another checked it: "checked by a second reviewer", "verified", "cross-checked", "a 10% sample was screened by a second reviewer"; not a validated tool or checklist. (Requiring a person with every check verb was tried: recall fell much more than precision rose.)

- Matches (case ignored):
  - Any of:
    - `\b(cross|double|re)[\s-]?check(ed|ing|s)?\b`
    - `\bchecked\b`
    - `\bverif(ied|y|ying|ication)\b`
    - `(?<!a\s)(?<!pre-)\bvalidat(ed|e|es|ing|ion)\b(?!\s+(\w+\s+)?(tools?|instruments?|checklists?|scales?|questionnaires?|measures?|criteria|appraisal))`
    - `\bre-?(appli(ed|cation)|apply|apprais\w*|assess\w*|screen\w*|cod(ed|ing))\b`
    - `\baudit(ed|ing)\b`
    - `\bco-?screen\w*`
    - `\b(reviewed|scrutini[sz]ed|commented\s+on|supervised|overseen|confirmed)\s+by\b`
    - `\b(a\s+)?(second|another)\s+(\w+\s+)?(reviewer|researcher|author|coder|rater|investigator)\b[^.;]{0,60}?\b(screened|coded|reviewed|extracted|assessed|rated|appraised|read)\b`
    - `\b\d+(\.\d+)?\s?%[^.;]{0,80}?\b(by|with)\s+(a|an|the)\s+(second|third|another|other|independent)\s+(\w+\s+)?(reviewer|researcher|author|coder|rater|investigator|team\s+member)s?\b`
    - `\b(random\s+)?(sample|subset|proportion)\s+of\b[^.;]{0,60}?\b(checked|screened|coded|assessed|rated|reviewed|appraised|extracted)\b[^.;]{0,30}?\bby\b`
    - `\ba\s+check\s+of\b`
- Not counted when the sentence has:
  - Any of (not checks of the search (reference lists, search filters) or "respondent validation" as a quality criterion; not the writing of the manuscript or a CRediT role list ("Validation, AB"), which come with the authors' contributions (as for Discussed). (Testing it only in the clause of the check was tried: no effect, as clauses split only at ";" and a few joining words.)):
    - `\b(reference\s+lists?|search\s+(strateg(y|ies)|strings?|filters?|terms|results)|the\s+search|searching|databases?|tables\s+of\s+contents|librarians?|(respondent|member)\s+validation)\b`
    - `\b(read|reviewed|revised|approved|agreed\s+to)\s+(and\s+\w+\s+)?(the|this)\s+(final|published|submitted|current)\s+(version|manuscript|draft)`
    - `\b(final|published)\s+version\s+of\s+the\s+(manuscript|paper|article)`
    - `\baccountable\s+for\b`
    - `\b(the|this)\s+manuscript\b`
    - `\b(initial|first)\s+draft\s+of\s+the\s+(manuscript|paper|article|study|review)\b`
    - `\b(results|findings|introduction)\s+(\w+\s+){0,2}and\s+(the\s+)?discussion\b`
    - `\b(data\s+curation|formal\s+analysis|project\s+administration|funding\s+acquisition|writing\s*[-–—,]\s*(original|review))\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

Counted when the stage of the row is `selection`:

- Use words (`checking_stages`), any of:
  - `(?<!met\sthe\s)(?<!meet\sthe\s)(?<!meeting\sthe\s)(?<!fulfilled\sthe\s)(?<!fulfilling\sthe\s)\b(inclusion|exclusion)\b` (not "studies that met the inclusion criteria were coded" (as tool_uses))
  - phrase `screen/screens/screened/screening/screenings` = `\b(?:screen|screens|screened|screening|screenings)\b`
  - phrase `title/titles` = `\b(?:title|titles)\b`
  - phrase `abstract/abstracts` = `\b(?:abstract|abstracts)\b`
  - phrase `full text/texts` = `\bfull[\s\-\u2010\u2011\u2013]+(?:text|texts)\b`
  - phrase `fulltext/fulltexts` = `\b(?:fulltext|fulltexts)\b`
  - phrase `eligib*` = `\beligib\w*\b`
  - phrase `select/selected/selection/selecting` = `\b(?:select|selected|selection|selecting)\b`
  - phrase `extract*` = `\bextract\w*\b`
  - phrase `data charting` = `\bdata[\s\-\u2010\u2011\u2013]+charting\b`
  - phrase `apprais*` = `\bapprais\w*\b`
  - phrase `[methodological] quality` = `\b(?:methodological[\s\-\u2010\u2011\u2013]+)?quality\b`
  - phrase `risk of bias` = `\brisk[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+bias\b`
  - phrase `rigor/rigour` = `\b(?:rigor|rigour)\b`
  - phrase `CASP/MMAT/COREQ/checklist/checklists` = `\b(?:CASP|MMAT|COREQ|checklist|checklists)\b`

### The team discussed or agreed during selection

Id `check_selection_discussed`; status active.

**Reported if:** Selection = screening, data extraction and quality appraisal. Reviewers or the team discussed the work, met, agreed or reached consensus, or resolved disagreements by discussion.

**Not if:** Only one person is mentioned. "No consensus exists" about methods in general. Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

**What the tool counts** (dimension `checking`, item `Discussed`, use `selection`):

Entry: the team discussed, met, reached consensus; not "as discussed above"

- Matches (case ignored):
  - Any of (not the paper's Discussion section ("less weight in the discussion")):
    - `(?<!as\s)(?<!be\s)(?<!in\sthe\s)(?<!into\sthe\s)(?<!within\sthe\s)\bdiscuss(ed|ion|ions|ing)?\b(?!\s*/|\s+(above|below|later|elsewhere|in\s+(the\s+)?(discussion|introduction|next|previous|following|limitations)|sections?|papers?|chapters?))`
    - `\bconsensus\b`
    - `\b(reach|reached|reaching|came\s+to|come\s+to|arrive[ds]?\s+at|by)\s+(an?\s+|mutual\s+)?agreement\b`
    - `(?<!pre-)(?<!pre)\b(agreed|reconciled|reconciling|deliberat(ed|ion|ions|ing))\b`
    - `\bpeer\s+debrief\w*`
    - `\b(team|reviewers|authors|researchers|coders)\s+(\w+\s+){0,2}met\b`
    - `\b(team|regular|frequent|weekly|monthly|consensus|research)\s+meetings?\b`
- Not counted when the sentence has:
  - Any of (not the literature or the included studies discussing something):
    - `\b(no|little|lack\s+of)\s+consensus\s+(exists|on|about|regarding)\b`
    - `\b(studies|papers|articles|literature|commentaries|reports)\s+(\w+\s+){0,4}discuss(ed|ing|es)?\b`
    - `\bdiscussion\s+(articles?|pieces?|documents?)\b`
    - `\bfindings\s+and\s+discussion\b`
    - `\bdiscussed\s+in\s+(the\s+)?(\w+\s+){0,2}literature\b`
    - `\b(read|reviewed|revised|approved|agreed\s+to)\s+(and\s+\w+\s+)?(the|this)\s+(final|published|submitted|current)\s+(version|manuscript|draft)`
    - `\b(final|published)\s+version\s+of\s+the\s+(manuscript|paper|article)`
    - `\baccountable\s+for\b`
    - `\b(the|this)\s+manuscript\b`
    - `\b(initial|first)\s+draft\s+of\s+the\s+(manuscript|paper|article|study|review)\b`
    - `\b(results|findings|introduction)\s+(\w+\s+){0,2}and\s+(the\s+)?discussion\b`
    - `\b(data\s+curation|formal\s+analysis|project\s+administration|funding\s+acquisition|writing\s*[-–—,]\s*(original|review))\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

Counted when the stage of the row is `selection`:

- Use words (`checking_stages`), any of:
  - `(?<!met\sthe\s)(?<!meet\sthe\s)(?<!meeting\sthe\s)(?<!fulfilled\sthe\s)(?<!fulfilling\sthe\s)\b(inclusion|exclusion)\b` (not "studies that met the inclusion criteria were coded" (as tool_uses))
  - phrase `screen/screens/screened/screening/screenings` = `\b(?:screen|screens|screened|screening|screenings)\b`
  - phrase `title/titles` = `\b(?:title|titles)\b`
  - phrase `abstract/abstracts` = `\b(?:abstract|abstracts)\b`
  - phrase `full text/texts` = `\bfull[\s\-\u2010\u2011\u2013]+(?:text|texts)\b`
  - phrase `fulltext/fulltexts` = `\b(?:fulltext|fulltexts)\b`
  - phrase `eligib*` = `\beligib\w*\b`
  - phrase `select/selected/selection/selecting` = `\b(?:select|selected|selection|selecting)\b`
  - phrase `extract*` = `\bextract\w*\b`
  - phrase `data charting` = `\bdata[\s\-\u2010\u2011\u2013]+charting\b`
  - phrase `apprais*` = `\bapprais\w*\b`
  - phrase `[methodological] quality` = `\b(?:methodological[\s\-\u2010\u2011\u2013]+)?quality\b`
  - phrase `risk of bias` = `\brisk[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+bias\b`
  - phrase `rigor/rigour` = `\b(?:rigor|rigour)\b`
  - phrase `CASP/MMAT/COREQ/checklist/checklists` = `\b(?:CASP|MMAT|COREQ|checklist|checklists)\b`

### A third person resolved disagreements during selection

Id `check_selection_third_person`; status active.

**Reported if:** Selection = screening, data extraction and quality appraisal. A further person (third reviewer, senior author, the wider team as arbiter) decided or was available to decide when the others disagreed.

**Not if:** The further person only took part in discussion, with no role in settling disagreements (record under discussed). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

**What the tool counts** (dimension `checking`, item `Third person`, use `selection`):

Entry 1 of 3: a further person settled disagreements: third / senior reviewer, arbiter

- Matches (case ignored):
  - Any of:
    - `\barbit(er|ers|rat\w*)\b`
    - `\badjudicat\w*`
- Negation: not checked (the negation is part of the item).

Entry 2 of 3: a third / senior person counts near a disagreement (not "verified by a third author", "the first and third authors coded")

- Matches (case ignored):
  - `(?<!first\sand\s)(?<!second\sand\s)\b(third|fourth|senior|last)\s+(\w+\s+)?(reviewers?|authors?|researchers?|investigators?|team\s+members?|members?|persons?|raters?|coders?|assessors?)\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\bdisagree\w*\b`
    - `\bdiscrepanc\w*\b`
    - `\bconflicts?\b`
    - `\bdisput\w*\b`
    - `\bunresolved\b`
    - `\buncertain\w*\b`
    - `\bdifferences?\b`
    - `\bresol(ve|ved|ving|ution)\b`
    - `\bconsensus\b`
    - `\bnot\s+(be\s+)?(agree\w*|reached)\b`
    - `\bfinal\s+decision\b`
- Negation: not checked (the negation is part of the item).

Entry 3 of 3: "another reviewer was consulted" counts only near a disagreement

- Matches (case ignored):
  - `\b(another|an\s+additional|a\s+further|other|wider|whole|rest\s+of\s+the)\s+(\w+\s+)?(reviewers?|authors?|researchers?|investigators?|team(\s+members?)?|members?|persons?)\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\bdisagree\w*\b`
    - `\bdiscrepanc\w*\b`
    - `\bconflicts?\b`
    - `\bdisput\w*\b`
    - `\bunresolved\b`
    - `\buncertain\w*\b`
    - `\bdifferences?\s+of\s+opinion\b`
- Negation: not checked (the negation is part of the item).

Counted when the stage of the row is `selection`:

- Use words (`checking_stages`), any of:
  - `(?<!met\sthe\s)(?<!meet\sthe\s)(?<!meeting\sthe\s)(?<!fulfilled\sthe\s)(?<!fulfilling\sthe\s)\b(inclusion|exclusion)\b` (not "studies that met the inclusion criteria were coded" (as tool_uses))
  - phrase `screen/screens/screened/screening/screenings` = `\b(?:screen|screens|screened|screening|screenings)\b`
  - phrase `title/titles` = `\b(?:title|titles)\b`
  - phrase `abstract/abstracts` = `\b(?:abstract|abstracts)\b`
  - phrase `full text/texts` = `\bfull[\s\-\u2010\u2011\u2013]+(?:text|texts)\b`
  - phrase `fulltext/fulltexts` = `\b(?:fulltext|fulltexts)\b`
  - phrase `eligib*` = `\beligib\w*\b`
  - phrase `select/selected/selection/selecting` = `\b(?:select|selected|selection|selecting)\b`
  - phrase `extract*` = `\bextract\w*\b`
  - phrase `data charting` = `\bdata[\s\-\u2010\u2011\u2013]+charting\b`
  - phrase `apprais*` = `\bapprais\w*\b`
  - phrase `[methodological] quality` = `\b(?:methodological[\s\-\u2010\u2011\u2013]+)?quality\b`
  - phrase `risk of bias` = `\brisk[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+bias\b`
  - phrase `rigor/rigour` = `\b(?:rigor|rigour)\b`
  - phrase `CASP/MMAT/COREQ/checklist/checklists` = `\b(?:CASP|MMAT|COREQ|checklist|checklists)\b`

### Agreement between people measured during selection

Id `check_selection_agreement_statistic`; status active.

**Reported if:** Selection = screening, data extraction and quality appraisal. The paper reports agreement as a number (kappa, percent agreement, ICC) or explains why it was not calculated. Write in the comment which of the two (number, or reason for no number).

**Not if:** Agreement is mentioned only in words ("reached agreement"; record under discussed). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

**What the tool counts** (dimension `checking`, item `Agreement statistic`, use `selection`):

Entry: agreement as a number (kappa, % agreement, ICC), or why it was not calculated (so a negation is kept)

- Matches (case ignored):
  - Any of:
    - `\bkappa\b`
    - `\u03ba`
    - `\bICC\b`
    - `\bintra-?class\s+correlation`
    - `\b(inter|intra)[\s-]?(rater|reviewer|coder|observer|assessor|annotator)\s+(agreement|reliability)\b`
    - `\d\s?%\s+(\w+\s+){0,2}(agreement|concordance)\b`
    - `\bagreement\b[^.;]{0,60}?\d(\.\d+)?\s?%`
    - `\bagree(d|ment)\s+on\s+\d+\s*(/|of|out\s+of)\s*\d+`
    - `\b(percent(age)?|proportion|rate)\s+of\s+agreement\b`
    - `\bagreement\s+rate\b`
    - `\bKrippendorff`
- Negation: not checked (the negation is part of the item).

Counted when the stage of the row is `selection`:

- Use words (`checking_stages`), any of:
  - `(?<!met\sthe\s)(?<!meet\sthe\s)(?<!meeting\sthe\s)(?<!fulfilled\sthe\s)(?<!fulfilling\sthe\s)\b(inclusion|exclusion)\b` (not "studies that met the inclusion criteria were coded" (as tool_uses))
  - phrase `screen/screens/screened/screening/screenings` = `\b(?:screen|screens|screened|screening|screenings)\b`
  - phrase `title/titles` = `\b(?:title|titles)\b`
  - phrase `abstract/abstracts` = `\b(?:abstract|abstracts)\b`
  - phrase `full text/texts` = `\bfull[\s\-\u2010\u2011\u2013]+(?:text|texts)\b`
  - phrase `fulltext/fulltexts` = `\b(?:fulltext|fulltexts)\b`
  - phrase `eligib*` = `\beligib\w*\b`
  - phrase `select/selected/selection/selecting` = `\b(?:select|selected|selection|selecting)\b`
  - phrase `extract*` = `\bextract\w*\b`
  - phrase `data charting` = `\bdata[\s\-\u2010\u2011\u2013]+charting\b`
  - phrase `apprais*` = `\bapprais\w*\b`
  - phrase `[methodological] quality` = `\b(?:methodological[\s\-\u2010\u2011\u2013]+)?quality\b`
  - phrase `risk of bias` = `\brisk[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+bias\b`
  - phrase `rigor/rigour` = `\b(?:rigor|rigour)\b`
  - phrase `CASP/MMAT/COREQ/checklist/checklists` = `\b(?:CASP|MMAT|COREQ|checklist|checklists)\b`

### People outside the review team took part in selection

Id `check_selection_outside`; status draft.

**Reported if:** Selection = screening, data extraction and quality appraisal. People outside the review team (patients, the public, practitioners, an advisory or steering group, experts) did a selection step or commented on it (e.g. helped screen or appraise studies).

**Not if:** Outside advice only on the protocol, the question or the search (neither stage; note it in the paper notes). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

The tool does not look for this item yet.

### Two or more people did an analysis step independently

Id `check_analysis_independent`; status active.

**Reported if:** Analysis = coding, developing themes, synthesis, writing the findings, and assessing confidence in the findings (e.g. CERQual). Two or more people did the step independently or in duplicate ("two reviewers independently coded"), for all or some studies.

**Not if:** Several people are named but the paper does not say they worked independently (record under check_analysis_discussed or check_analysis_checked if that fits). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

**What the tool counts** (dimension `checking`, item `Independent`, use `analysis`):

Entry: "two reviewers independently screened", "in duplicate", "double coded"; not "independent of", "independent studies"

- Matches (case ignored):
  - Any of (not a third independent reviewer who settles disagreements (Third person)):
    - `\bindependently\b`
    - `(?<!third\s)(?<!fourth\s)\bindependent\s+(?!third\b)(reviewers?|researchers?|authors?|raters?|coders?|investigators?|assessors?|team\s+members?|members?|review|reviewing|screening|coding|assessments?|appraisals?|extraction)\b`
    - `\bin\s+(duplicate|parallel)\b`
    - `\b(double|dual)[\s-]+(screen|review|cod|extract|rat|apprais)\w*`
    - `\b(assessed|screened|coded|rated|appraised|reviewed|extracted|read)\s+(\w+\s+){0,3}individually\b`
    - `\bindividually\s+(assessed|screened|coded|rated|appraised|reviewed|extracted|read)\b`
    - `\bblind(ly|ed)?\s+(screen|review|analys|apprais|cod|assess|rat)\w*`
    - `\b(two|three|both|each)\b[^.;]{0,60}?\bseparately\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

Counted when the stage of the row is `analysis`:

- Use words (`checking_stages`), any of:
  - phrase `analys*/analyz*` = `\b(?:analys\w*|analyz\w*)\b`
  - phrase `code/codes/coded/coding/coder/coders` = `\b(?:code|codes|coded|coding|coder|coders)\b`
  - phrase `codebook/codebooks` = `\b(?:codebook|codebooks)\b`
  - phrase `theme/themes/thematic` = `\b(?:theme|themes|thematic)\b`
  - phrase `synthes*` = `\bsynthes\w*\b`
  - phrase `categor*` = `\bcategor\w*\b`
  - phrase `interpret*` = `\binterpret\w*\b`
  - phrase `CERQual/GRADE-CERQual/GRADECERQual` = `\b(?:CERQual|GRADE\-CERQual|GRADECERQual)\b` ("GRADE CERQual" with a space: only "CERQual" is the use word)

### One person did an analysis step and another checked it

Id `check_analysis_checked`; status active; a person decides (never counted automatically).

**Reported if:** Analysis = coding, developing themes, synthesis, writing the findings, and assessing confidence in the findings (e.g. CERQual). Another person checked, verified, re-applied or audited the work of the first, for all or a sample of studies ("25% were checked by a second reviewer"). Write in the comment whether it was all or a sample.

**Not if:** Two people worked independently and then compared (record under independent). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

**What the tool counts** (dimension `checking`, item `Checked`, use `analysis`):

Entry: one person did the step and another checked it: "checked by a second reviewer", "verified", "cross-checked", "a 10% sample was screened by a second reviewer"; not a validated tool or checklist. (Requiring a person with every check verb was tried: recall fell much more than precision rose.)

- Matches (case ignored):
  - Any of:
    - `\b(cross|double|re)[\s-]?check(ed|ing|s)?\b`
    - `\bchecked\b`
    - `\bverif(ied|y|ying|ication)\b`
    - `(?<!a\s)(?<!pre-)\bvalidat(ed|e|es|ing|ion)\b(?!\s+(\w+\s+)?(tools?|instruments?|checklists?|scales?|questionnaires?|measures?|criteria|appraisal))`
    - `\bre-?(appli(ed|cation)|apply|apprais\w*|assess\w*|screen\w*|cod(ed|ing))\b`
    - `\baudit(ed|ing)\b`
    - `\bco-?screen\w*`
    - `\b(reviewed|scrutini[sz]ed|commented\s+on|supervised|overseen|confirmed)\s+by\b`
    - `\b(a\s+)?(second|another)\s+(\w+\s+)?(reviewer|researcher|author|coder|rater|investigator)\b[^.;]{0,60}?\b(screened|coded|reviewed|extracted|assessed|rated|appraised|read)\b`
    - `\b\d+(\.\d+)?\s?%[^.;]{0,80}?\b(by|with)\s+(a|an|the)\s+(second|third|another|other|independent)\s+(\w+\s+)?(reviewer|researcher|author|coder|rater|investigator|team\s+member)s?\b`
    - `\b(random\s+)?(sample|subset|proportion)\s+of\b[^.;]{0,60}?\b(checked|screened|coded|assessed|rated|reviewed|appraised|extracted)\b[^.;]{0,30}?\bby\b`
    - `\ba\s+check\s+of\b`
- Not counted when the sentence has:
  - Any of (not checks of the search (reference lists, search filters) or "respondent validation" as a quality criterion; not the writing of the manuscript or a CRediT role list ("Validation, AB"), which come with the authors' contributions (as for Discussed). (Testing it only in the clause of the check was tried: no effect, as clauses split only at ";" and a few joining words.)):
    - `\b(reference\s+lists?|search\s+(strateg(y|ies)|strings?|filters?|terms|results)|the\s+search|searching|databases?|tables\s+of\s+contents|librarians?|(respondent|member)\s+validation)\b`
    - `\b(read|reviewed|revised|approved|agreed\s+to)\s+(and\s+\w+\s+)?(the|this)\s+(final|published|submitted|current)\s+(version|manuscript|draft)`
    - `\b(final|published)\s+version\s+of\s+the\s+(manuscript|paper|article)`
    - `\baccountable\s+for\b`
    - `\b(the|this)\s+manuscript\b`
    - `\b(initial|first)\s+draft\s+of\s+the\s+(manuscript|paper|article|study|review)\b`
    - `\b(results|findings|introduction)\s+(\w+\s+){0,2}and\s+(the\s+)?discussion\b`
    - `\b(data\s+curation|formal\s+analysis|project\s+administration|funding\s+acquisition|writing\s*[-–—,]\s*(original|review))\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

Counted when the stage of the row is `analysis`:

- Use words (`checking_stages`), any of:
  - phrase `analys*/analyz*` = `\b(?:analys\w*|analyz\w*)\b`
  - phrase `code/codes/coded/coding/coder/coders` = `\b(?:code|codes|coded|coding|coder|coders)\b`
  - phrase `codebook/codebooks` = `\b(?:codebook|codebooks)\b`
  - phrase `theme/themes/thematic` = `\b(?:theme|themes|thematic)\b`
  - phrase `synthes*` = `\bsynthes\w*\b`
  - phrase `categor*` = `\bcategor\w*\b`
  - phrase `interpret*` = `\binterpret\w*\b`
  - phrase `CERQual/GRADE-CERQual/GRADECERQual` = `\b(?:CERQual|GRADE\-CERQual|GRADECERQual)\b` ("GRADE CERQual" with a space: only "CERQual" is the use word)

### The team discussed or agreed during analysis

Id `check_analysis_discussed`; status active.

**Reported if:** Analysis = coding, developing themes, synthesis, writing the findings, and assessing confidence in the findings (e.g. CERQual). Reviewers or the team discussed the work, met, agreed or reached consensus, or resolved disagreements by discussion.

**Not if:** Only one person is mentioned. "No consensus exists" about methods in general. Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

**What the tool counts** (dimension `checking`, item `Discussed`, use `analysis`):

Entry: the team discussed, met, reached consensus; not "as discussed above"

- Matches (case ignored):
  - Any of (not the paper's Discussion section ("less weight in the discussion")):
    - `(?<!as\s)(?<!be\s)(?<!in\sthe\s)(?<!into\sthe\s)(?<!within\sthe\s)\bdiscuss(ed|ion|ions|ing)?\b(?!\s*/|\s+(above|below|later|elsewhere|in\s+(the\s+)?(discussion|introduction|next|previous|following|limitations)|sections?|papers?|chapters?))`
    - `\bconsensus\b`
    - `\b(reach|reached|reaching|came\s+to|come\s+to|arrive[ds]?\s+at|by)\s+(an?\s+|mutual\s+)?agreement\b`
    - `(?<!pre-)(?<!pre)\b(agreed|reconciled|reconciling|deliberat(ed|ion|ions|ing))\b`
    - `\bpeer\s+debrief\w*`
    - `\b(team|reviewers|authors|researchers|coders)\s+(\w+\s+){0,2}met\b`
    - `\b(team|regular|frequent|weekly|monthly|consensus|research)\s+meetings?\b`
- Not counted when the sentence has:
  - Any of (not the literature or the included studies discussing something):
    - `\b(no|little|lack\s+of)\s+consensus\s+(exists|on|about|regarding)\b`
    - `\b(studies|papers|articles|literature|commentaries|reports)\s+(\w+\s+){0,4}discuss(ed|ing|es)?\b`
    - `\bdiscussion\s+(articles?|pieces?|documents?)\b`
    - `\bfindings\s+and\s+discussion\b`
    - `\bdiscussed\s+in\s+(the\s+)?(\w+\s+){0,2}literature\b`
    - `\b(read|reviewed|revised|approved|agreed\s+to)\s+(and\s+\w+\s+)?(the|this)\s+(final|published|submitted|current)\s+(version|manuscript|draft)`
    - `\b(final|published)\s+version\s+of\s+the\s+(manuscript|paper|article)`
    - `\baccountable\s+for\b`
    - `\b(the|this)\s+manuscript\b`
    - `\b(initial|first)\s+draft\s+of\s+the\s+(manuscript|paper|article|study|review)\b`
    - `\b(results|findings|introduction)\s+(\w+\s+){0,2}and\s+(the\s+)?discussion\b`
    - `\b(data\s+curation|formal\s+analysis|project\s+administration|funding\s+acquisition|writing\s*[-–—,]\s*(original|review))\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

Counted when the stage of the row is `analysis`:

- Use words (`checking_stages`), any of:
  - phrase `analys*/analyz*` = `\b(?:analys\w*|analyz\w*)\b`
  - phrase `code/codes/coded/coding/coder/coders` = `\b(?:code|codes|coded|coding|coder|coders)\b`
  - phrase `codebook/codebooks` = `\b(?:codebook|codebooks)\b`
  - phrase `theme/themes/thematic` = `\b(?:theme|themes|thematic)\b`
  - phrase `synthes*` = `\bsynthes\w*\b`
  - phrase `categor*` = `\bcategor\w*\b`
  - phrase `interpret*` = `\binterpret\w*\b`
  - phrase `CERQual/GRADE-CERQual/GRADECERQual` = `\b(?:CERQual|GRADE\-CERQual|GRADECERQual)\b` ("GRADE CERQual" with a space: only "CERQual" is the use word)

### A third person resolved disagreements during analysis

Id `check_analysis_third_person`; status draft.

**Reported if:** Analysis = coding, developing themes, synthesis, writing the findings, and assessing confidence in the findings (e.g. CERQual). A further person (third reviewer, senior author, the wider team as arbiter) decided or was available to decide when the others disagreed.

**Not if:** The further person only took part in discussion, with no role in settling disagreements (record under discussed). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

The tool does not look for this item yet.

### Agreement between people measured during analysis

Id `check_analysis_agreement_statistic`; status draft.

**Reported if:** Analysis = coding, developing themes, synthesis, writing the findings, and assessing confidence in the findings (e.g. CERQual). The paper reports agreement as a number (kappa, percent agreement, ICC) or explains why it was not calculated. Write in the comment which of the two (number, or reason for no number).

**Not if:** Agreement is mentioned only in words ("reached agreement"; record under discussed). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

The tool does not look for this item yet.

### People outside the review team took part in analysis

Id `check_analysis_outside`; status draft.

**Reported if:** Analysis = coding, developing themes, synthesis, writing the findings, and assessing confidence in the findings (e.g. CERQual). People outside the review team (patients, the public, practitioners, an advisory or steering group, experts) did an analysis step or commented on it (e.g. themes or findings shown to them, member checking of the synthesis).

**Not if:** Outside advice only on the protocol, the question or the search (neither stage; note it in the paper notes). Also excluded are cases where the check is inside an included study (e.g. the primary study used member checking), or the stage cannot be told even from the heading or the sentences around it (record the paper as unclear and say why).

The tool does not look for this item yet.

## Big Q / small q markers

### Checking at the analysis stage for accuracy or to reduce bias

Id `q_consensus_accuracy`; status draft.

**Reported if:** Checking by several people at the analysis stage (any check_analysis_* item) is described as a way to reduce bias, ensure accuracy, consistency or reliability, or confirm correct coding.

**Not if:** Discussion is described as a way to develop, deepen or challenge interpretation (record that under q_interpretation; if the paper gives both purposes, record both). Checking with no stated purpose is recorded only under its check_analysis_* item. Checking at the selection stage does not count.

The tool does not look for this item yet.

### Themes "emerged"

Id `q_themes_emerged`; status active.

**Reported if:** The methods say themes emerged from, or were found in, the data.

**Not if:** The word is used for something else (e.g. "emerging evidence", "emerging methods").

**What the tool counts** (dimension `q_markers`, item `Themes emerged`):

Entry: "themes emerged", "emergent themes", "codes emerged from the data"; not "emerging evidence / research / literature"

- Matches (case ignored):
  - Any of:
    - `\b(themes?|sub-?themes?|codes?|concepts?|categor(y|ies)|patterns?|analys[ie]s|findings|insights?|constructs?|ideas)\b[^.;]{0,50}?\bemerg(e|ed|es|ing)\b`
    - `\bemerg(ed|ing|ent)\s+([\w-]+\s+){0,2}(themes?|sub-?themes?|codes?|concepts?|categor(y|ies)|patterns?|analys[ie]s|insights?)\b`
    - `\b(allow|allowed|allowing|let)\b[^.;]{0,30}?\bto\s+emerge\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Analysis described as the reviewers' interpretation

Id `q_interpretation`; status draft.

**Reported if:** The analysis is described as depending on the reviewers' interpretation, judgement, insight or inference (e.g. "reviewers inferred", "dependent on the judgement of the reviewers"), or discussion is used to develop interpretation.

**Not if:** "Interpretation" is only something to check for consistency (e.g. "check consistency of interpretation").

The tool does not look for this item yet.

### Going beyond the primary studies

Id `q_going_beyond`; status active.

**Reported if:** The paper says the synthesis went beyond the primary studies, or produced new concepts, explanations, hypotheses or theory, or made themes more abstract.

**Not if:** The paper only lists or summarises the themes of the primary studies. (Overlaps with stage_3; record both.)

**What the tool counts** (dimension `q_markers`, item `Going beyond`):

Entry: going beyond the primary studies, new concepts or theory, more abstract themes (overlaps stage 3)

- Matches (case ignored):
  - Any of (not "new concepts were created" while coding, "data abstraction", "higher order themes" (stage 3 has those)):
    - `\b(go|goes|going|went|gone)[\u2018\u2019\u201C\u201D"\x27]?\s+[\u2018\u2019\u201C\u201D"\x27]?beyond\b`
    - `\b(new|novel|original)\s+(\w+\s+)?(explanations?|hypothes[ie]s|theor(y|ies)|interpretations?|insights?|understandings?|knowledge|meanings?|lines?\s+of\s+argument)\b`
    - `\b(new|novel)\s+(interpretive|interpretative|theoretical|conceptual|analytical)\s+(constructs?|concepts?|models?|frameworks?)\b`
    - `\bhigher[\s-](level|order)\s+(of\s+)?(understanding|interpretations?|concepts?|constructs?|explanations?|insights?|abstraction)\b`
    - `\blevels?\s+of\s+abstraction\b`
    - `\bmore\s+abstract\b`
    - `\bthird[\s-]order\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Inductive analysis, with prior framework set aside

Id `q_inductive`; status active.

**Reported if:** The analysis is described as inductive, or the reviewers set aside a prior framework or the review questions to start from the findings.

**Not if:** "Inductive" only names the type of codes, with a fixed codebook applied. A hybrid (inductive and deductive) approach counts: write "hybrid" in comment.

**What the tool counts** (dimension `q_markers`, item `Inductive`):

Entry 1 of 2: inductive analysis, a prior framework or the questions set aside ("without a priori codes", "data-driven"); a hybrid counts two entries: "not inductive" or "deductive rather than inductive" is a negation; "without a priori codes" has its negation in the item

- Matches (case ignored):
  - Any of ("set aside" only with what was set aside ("time was set aside" is not; idea tried)):
    - `\binductiv(e|ely)\b`
    - `\b(set|setting|put|putting)\s+((\w+\s+){0,3}(assumptions?|preconceptions?|pre-?conceptions?|frameworks?|theor(y|ies)|questions?|bias(es)?|beliefs?|knowledge|expectations?|views?|ideas?|experiences?|interests?|perspectives?|judge?ments?|opinions?)\s+aside|aside\s+(\w+\s+){0,3}(assumptions?|preconceptions?|pre-?conceptions?|frameworks?|theor(y|ies)|questions?|bias(es)?|beliefs?|knowledge|expectations?|views?|ideas?|experiences?|interests?|perspectives?|judge?ments?|opinions?))\b`
    - `\b(assumptions?|preconceptions?|pre-?conceptions?|frameworks?|theor(y|ies)|questions?|bias(es)?|beliefs?|knowledge|expectations?|views?|ideas?|experiences?|interests?|perspectives?|judge?ments?|opinions?)\s+(\w+\s+){0,2}(set|put)\s+aside\b`
    - `\bdata[\s-]driven\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

Entry 2 of 2:

- Matches (case ignored):
  - `\bwithout\s+(an?\s+|any\s+)?(a\s+priori|pre-?(determined|defined|existing|formulated|conceived)|predetermined|prior)\s+(\w+\s+)?(codes?|framework|frameworks|categories|structures?|themes|assumptions|theor(y|ies)|models?)\b`
- Negation: not checked (the negation is part of the item).

### Reflexivity

Id `q_reflexivity`; status active; a person decides (never counted automatically).

**Reported if:** The paper reports the reviewers' reflexivity, positionality, or how their views shaped the analysis.

**Not if:** Reflexivity is only listed as a limitation, with no content.

**What the tool counts** (dimension `q_markers`, item `Reflexivity`):

Entry: reflexivity, positionality, the reviewers' backgrounds and views

- Matches (case ignored):
  - Any of:
    - `\breflexivity\b`
    - `\breflexively\b`
    - `\breflexive\s+(journals?|logs?|notes|diar(y|ies)|team|approach|stance|practices?|discussions?|questions?|accounts?|process|blogs?|statements?|memos?|thinking|reflection)\b`
    - `\bpositionality\b`
    - `\b(our|the\s+(authors|reviewers|researchers|team)[\x27\u2019]?s?)\s+(own\s+)?(\w+\s+)?(backgrounds?|preconceptions?|assumptions|positions?|perspectives|experiences?|beliefs)\b[^.;]{0,80}?\b(influenc\w*|shap\w*|affect\w*|impact\w*|interpret\w*|bias\w*)\b`
    - `\b(authors?|reviewers?|researchers?|coders?)[\x27\u2019]?s?\s+(\w+\s+){0,2}(backgrounds?|disciplines|disciplinary\s+backgrounds?)\b`
- Not counted when the sentence has:
  - Any of (reflexivity as a criterion of an appraisal checklist (CASP, COREQ) (not the authors of the primary studies: "labels used by the authors in the primary studies")):
    - `\b(CASP|COREQ|JBI|checklists?|criteria|criterion|domains?|apprais\w*|quality)\b`
    - `\b(primary|included|original)\s+(stud(y|ies)|papers?|articles?)\b`
    - `\b(study|original)\s+authors\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### Philosophical or theoretical position

Id `q_position`; status draft.

**Reported if:** The paper states its philosophical or theoretical position (e.g. constructionist, interpretivist, critical realist).

**Not if:** Only the name of the method is given.

The tool does not look for this item yet.

## Tools

A tool row gets its use from the use words (see the items under Tools): the nearest use word wins, in the same clause, then the same sentence, then the sentences around it, then the heading. The names of tools:

- **NVivo**: "N-Vivo"
  - `\bN-?Vivo(\s*\d+(\.\d+)?)?\b`
- **ATLAS.ti**
  - phrase `ATLAS.ti` = `\bATLAS\.ti\b`
  - phrase `ATLASti` = `\bATLASti\b`
  - phrase `ATLAS ti` = `\bATLAS[\s\-\u2010\u2011\u2013]+ti\b`
  - phrase `ATLAS. ti` = `\bATLAS\.[\s\-\u2010\u2011\u2013]+ti\b`
- **MAXQDA**
  - phrase `MAXQDA` = `\bMAXQDA\b`
- **Dedoose**
  - phrase `Dedoose` = `\bDedoose\b`
- **EPPI-Reviewer**
  - phrase `EPPIReviewer` = `\bEPPIReviewer\b`
  - phrase `EPPI Reviewer` = `\bEPPI[\s\-\u2010\u2011\u2013]+Reviewer\b`
- **Manual**
  - `\bmanual(ly)?\s+cod(ed|ing)\b`
  - `\bcod(ed|ing)\s+(manually|by\s+hand)\b`
  - `\bsticky\s+notes\b`
  - `\bpost-?it\b`
  - `\bpen\s+and\s+paper\b`
  - `\bwhiteboard\b`
  - `\b(cod(ed|ing)|completed|done|conducted|carried\s+out)\s+on\s+paper\b`
  - `\b(cod(ed|ing)|analy[sz](ed|ing|is)|organi[sz](ed|ation|ing))\b[^.;]{0,60}?\bby\s+hand\b`
  - `\bmanual(ly)?\s+(colou?r[\s-]?cod\w*|analy[sz]\w*|synthes\w*)\b`
  - `\b(analy[sz]ed|synthesi[sz]ed)\s+manually\b`
- **Excel / Spreadsheet** (case matters)
  - `\bExcel\b`
  - `\bEXCEL\b`
  - `\bexcel\s+(spread\s?)?(sheets?|files?|workbooks?|templates?|databases?)\b`
  - `\b[Ss]pread\s?sheets?\b`
  - `\bSPREAD\s?SHEETS?\b`
  - `\bGoogle\s+[Ss]heets\b`
  - `\bGOOGLE\s+SHEETS\b`
- **Word** (case matters)
  - `\b(Microsoft|MICROSOFT|MS)[\s-]+(Word|WORD)\b`
- **Covidence**
  - phrase `Covidence` = `\bCovidence\b`
- **Rayyan**
  - phrase `Rayyan` = `\bRayyan\b`
- **EndNote** (case matters)
  - `\b(End[Nn]ote|ENDNOTE)(X?\d+)?\b`
- **Zotero**
  - phrase `Zotero` = `\bZotero\b`
- **Mendeley**
  - phrase `Mendeley` = `\bMendeley\b`
- **RefWorks**
  - phrase `RefWorks` = `\bRefWorks\b`
  - phrase `Ref Works` = `\bRef[\s\-\u2010\u2011\u2013]+Works\b`
- **Reference Manager** (case matters)
  - phrase `Reference Manager` = `\bReference[\s\-\u2010\u2011\u2013]+Manager\b`
- **DistillerSR**
  - phrase `DistillerSR` = `\bDistillerSR\b`
  - phrase `Distiller SR` = `\bDistiller[\s\-\u2010\u2011\u2013]+SR\b`
- **Abstrackr**
  - phrase `Abstrackr` = `\bAbstrackr\b`
- **ASReview**
  - phrase `ASReview` = `\bASReview\b`
- **HyperRESEARCH**: names that were missed, and a list of tools seen since 2016 (RevMan and SPSS left out: quantitative part). Names that are also words need a strict form.
  - phrase `HyperRESEARCH` = `\bHyperRESEARCH\b`
  - phrase `Hyper RESEARCH` = `\bHyper[\s\-\u2010\u2011\u2013]+RESEARCH\b`
- **EROS** (case matters)
  - phrase `EROS` = `\bEROS\b`
  - phrase `Early Review Organising/Organizing Software` = `\bEarly[\s\-\u2010\u2011\u2013]+Review[\s\-\u2010\u2011\u2013]+(?:Organising|Organizing)[\s\-\u2010\u2011\u2013]+Software\b`
- **Papers (app)** (case matters)
  - `\bPapers\s+(for\s+Mac|app|\d)\b`
  - `\bReadCube(\s+Papers)?\b`
- **QDA Miner**
  - phrase `QDAMiner` = `\bQDAMiner\b`
  - phrase `QDA Miner` = `\bQDA[\s\-\u2010\u2011\u2013]+Miner\b`
- **Quirkos**
  - phrase `Quirkos` = `\bQuirkos\b`
- **Taguette**
  - phrase `Taguette` = `\bTaguette\b`
- **QualCoder**
  - phrase `QualCoder` = `\bQualCoder\b`
- **RQDA**
  - phrase `RQDA` = `\bRQDA\b`
- **f4analyse**
  - phrase `f4analyse/f4analysis` = `\b(?:f4analyse|f4analysis)\b`
  - phrase `f4 analyse/analysis` = `\bf4[\s\-\u2010\u2011\u2013]+(?:analyse|analysis)\b`
- **Delve (software)** (case matters)
  - `\bDelve\s+(software|tool|platform|\(|qualitative)`
- **JBI SUMARI**
  - phrase `SUMARI` = `\bSUMARI\b`
- **CADIMA**
  - phrase `CADIMA` = `\bCADIMA\b`
- **REDCap**
  - phrase `REDCap` = `\bREDCap\b`
- **Google Forms / Docs**
  - phrase `Google Form/Forms/Doc/Docs/Drive` = `\bGoogle[\s\-\u2010\u2011\u2013]+(?:Form|Forms|Doc|Docs|Drive)\b`
- **Microsoft Access** (case matters)
  - phrase `MS Access` = `\bMS[\s\-\u2010\u2011\u2013]+Access\b`
  - phrase `Microsoft Access` = `\bMicrosoft[\s\-\u2010\u2011\u2013]+Access\b`
- **Airtable**
  - phrase `Airtable` = `\bAirtable\b`
- **SRA (Systematic Review Accelerator)**
  - phrase `Systematic Review Accelerator` = `\bSystematic[\s\-\u2010\u2011\u2013]+Review[\s\-\u2010\u2011\u2013]+Accelerator\b`
  - phrase `SRA Deduplicator/dedupe/Helper/tool/tools` = `\bSRA[\s\-\u2010\u2011\u2013]+(?:Deduplicator|dedupe|Helper|tool|tools)\b`
- **Deduklick**
  - phrase `Deduklick` = `\bDeduklick\b`
- **Nested Knowledge**
  - phrase `Nested Knowledge` = `\bNested[\s\-\u2010\u2011\u2013]+Knowledge\b`
- **Sysrev**
  - phrase `Sysrev` = `\bSysrev\b`
- **PICO Portal**
  - phrase `PICOPortal` = `\bPICOPortal\b`
  - phrase `PICO Portal` = `\bPICO[\s\-\u2010\u2011\u2013]+Portal\b`
- **Colandr**
  - phrase `Colandr` = `\bColandr\b`
- **SWIFT-Active Screener**
  - phrase `SWIFT Active Screener` = `\bSWIFT[\s\-\u2010\u2011\u2013]+Active[\s\-\u2010\u2011\u2013]+Screener\b`
  - phrase `SWIFT Review` = `\bSWIFT[\s\-\u2010\u2011\u2013]+Review\b`
- **RobotAnalyst**
  - phrase `RobotAnalyst` = `\bRobotAnalyst\b`
  - phrase `Robot Analyst` = `\bRobot[\s\-\u2010\u2011\u2013]+Analyst\b`
- **iSoQ**
  - phrase `iSoQ` = `\biSoQ\b`
- **Miro** (case matters)
  - `\bMiro\s+(board|whiteboard|software|platform|\()`
  - `\bon\s+Miro\b`
  - `\busing\s+Miro\b`
- **Padlet**
  - phrase `Padlet` = `\bPadlet\b`
- **Jamboard**
  - phrase `Jamboard` = `\bJamboard\b`
- **Notion (software)** (case matters)
  - `\bNotion\s+(software|workspace|database|app|\()`
  - `\b(using|in)\s+Notion\b`
- **Citavi**
  - phrase `Citavi` = `\bCitavi\b`
- **Paperpile**
  - phrase `Paperpile` = `\bPaperpile\b`
- **JabRef**
  - phrase `JabRef` = `\bJabRef\b`
- **Sciwheel**
  - phrase `Sciwheel` = `\bSciwheel\b`
- **LLM chatbot** (case matters)
  - `\bChatGPT`
  - `\bGPT-?([345](\.\d)?o?|4o)`
  - `\bOpenAI\s+o\d`
  - `\bClaude\s+(\d|AI|Sonnet|Opus|Haiku)`
  - `\bGemini\s+(\d|Pro|AI|Advanced|Flash)`
  - `\bBard\s+\(Google`
  - `\bCopilot\s+\(Microsoft`
  - `\b(Llama|LLaMA)[\s-]?\d`
  - `\bDeepSeek`
  - `\bMistral\s+(AI|Large|\d)`
  - `\bPerplexity\s+AI`
- **Elicit** (case matters)
  - `\bElicit\s+(\(|AI|tool|software|platform)`
  - `\b(using|via|with)\s+Elicit\b`
- **Consensus (AI)** (case matters)
  - `\bConsensus\s+(AI|app|\(https?|\.app)`
- **Connected Papers** (case matters)
  - phrase `Connected Papers` = `\bConnected[\s\-\u2010\u2011\u2013]+Papers\b`
- **ResearchRabbit**
  - phrase `ResearchRabbit` = `\bResearchRabbit\b`
  - phrase `Research Rabbit` = `\bResearch[\s\-\u2010\u2011\u2013]+Rabbit\b`
- **Litmaps** (case matters)
  - phrase `Litmap/Litmaps` = `\b(?:Litmap|Litmaps)\b`

## Other dimensions

### `registration`

Protocol registration

**PROSPERO**: final \b ("prosperous"); not PROSPERO searched for ongoing reviews

- Matches (case ignored):
  - Any of:
    - `\bPROSPERO\b`
    - `\bCRD\s?42\d{6,}\b`
- Not counted when the sentence has:
  - Any of (0.12.0: "this review was not registered" is no registration (items: registration says the protocol was registered or published)):
    - `\bPROSPERO\b[^.;]{0,60}?\b(were|was)\s+(also\s+)?searched\b`
    - `\bsearch(ed|ing)?\b[^.;]{0,60}?\bPROSPERO\b(?![^.;]{0,40}?\b(CRD|regist))`
    - `\b(this\s+)?(review|protocol)\s+(was|is|has)\s+not\s+(been\s+)?registered\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**OSF**

- Matches (case ignored):
  - phrase `OSF` = `\bOSF\b`
  - phrase `Open Science Framework` = `\bOpen[\s\-\u2010\u2011\u2013]+Science[\s\-\u2010\u2011\u2013]+Framework\b`
  - phrase `osf.io` = `\bosf\.io\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Other registry**

- Matches (case ignored):
  - phrase `INPLASY` = `\bINPLASY\b`
  - phrase `Research Registry` = `\bResearch[\s\-\u2010\u2011\u2013]+Registry\b`
  - phrase `researchregistry` = `\bresearchregistry\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Registered or published protocol**: "registered and published a peer-reviewed protocol" 0.12.0: "review ... published" matched "a review published in 2012" and "REVIEW published: 12 May 2015": only a review "registered"; "protocol (for this review) ... registered / published" allowed; not "not registered / published"

- Matches (case ignored):
  - Any of:
    - `\bprotocol\s+(?:[\w-]+\s+){0,5}?(was\s+|is\s+|has\s+been\s+)?(prospectively\s+|previously\s+)?(registered|published)\b`
    - `\breview\s+(was\s+|is\s+|has\s+been\s+)?(prospectively\s+|previously\s+)?registered\b`
    - `\b(registered|published)\s+protocol\b`
    - `\b(registered|published)\s+(and\s+(registered|published)\s+)?(a|the|our)\s+([\w-]+\s+){0,2}protocol\b`
    - `\bregistration\s+(number|no\.?|ID)\b`
- Not counted when the sentence has:
  - `\bnot\s+(been\s+)?(prospectively\s+)?(registered|published)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

### `appraisal_tools`

Checklists or criteria used to appraise the included studies (profile 0.10.0). Named, or cited by number where the reference list has the work. GRADE-CERQual is in assessments.

**CASP**

- Matches (case ignored):
  - phrase `CASP` = `\bCASP\b`
  - phrase `Critical Appraisal Skills Program/Programme` = `\bCritical[\s\-\u2010\u2011\u2013]+Appraisal[\s\-\u2010\u2011\u2013]+Skills[\s\-\u2010\u2011\u2013]+(?:Program|Programme)\b`
- Not counted when the sentence has:
  - `\b(study\s+|methodological\s+)?quality\s+(was|were)\s+not\s+(assessed|appraised|evaluated)\b` (0.12.0: "study quality was not assessed because ... CASP" is no use)
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**JBI**

- Matches (case ignored):
  - phrase `JBI` = `\bJBI\b`
  - phrase `QARI` = `\bQARI\b`
  - phrase `Joanna Briggs` = `\bJoanna[\s\-\u2010\u2011\u2013]+Briggs\b`
  - phrase `Qualitative Findings Critical Appraisal Scale` = `\bQualitative[\s\-\u2010\u2011\u2013]+Findings[\s\-\u2010\u2011\u2013]+Critical[\s\-\u2010\u2011\u2013]+Appraisal[\s\-\u2010\u2011\u2013]+Scale\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bBalancing\s+the\s+evidence:\s+incorporating\s+the\s+synthesis\s+of\s+qualitative\s+data`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**MMAT**

- Matches (case ignored):
  - phrase `MMAT` = `\bMMAT\b`
  - phrase `Mixed Methods Appraisal Tool` = `\bMixed[\s\-\u2010\u2011\u2013]+Methods[\s\-\u2010\u2011\u2013]+Appraisal[\s\-\u2010\u2011\u2013]+Tool\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**COREQ**

- Matches (case ignored):
  - phrase `COREQ` = `\bCOREQ\b`
  - phrase `Consolidated criteria for reporting qualitative research` = `\bConsolidated[\s\-\u2010\u2011\u2013]+criteria[\s\-\u2010\u2011\u2013]+for[\s\-\u2010\u2011\u2013]+reporting[\s\-\u2010\u2011\u2013]+qualitative[\s\-\u2010\u2011\u2013]+research\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bConsolidated\s+criteria\s+for\s+reporting\s+qualitative\s+research`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**SRQR**

- Matches (case ignored):
  - phrase `SRQR` = `\bSRQR\b`
  - phrase `Standards for Reporting Qualitative Research` = `\bStandards[\s\-\u2010\u2011\u2013]+for[\s\-\u2010\u2011\u2013]+Reporting[\s\-\u2010\u2011\u2013]+Qualitative[\s\-\u2010\u2011\u2013]+Research\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Hawker et al.**

- Matches (case ignored):
  - phrase `Hawker` = `\bHawker\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bAppraising\s+the\s+evidence:\s+reviewing\s+disparate\s+data\s+systematically`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Kmet et al. (QualSyst)**

- Matches (case ignored):
  - phrase `Kmet` = `\bKmet\b`
  - phrase `QualSyst` = `\bQualSyst\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bStandard\s+quality\s+assessment\s+criteria\s+for\s+evaluating\s+primary\s+research\s+papers`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Wallace et al.**

- Matches (case ignored):
  - `\bWallace\s+(et\s+al\.?|and|&)[^.;]{0,25}?\b2004\b` (the 2004 criteria; "Wallace et al., 2007" can be an included study)
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bMeeting\s+the\s+challenge:\s+developing\s+systematic\s+reviewing\s+in\s+social\s+policy`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**NICE checklist**: case matters ("a nice checklist"); the name in full

- Matches (case matters):
  - Any of:
    - `\b(NICE|National\s+Institute\s+for\s+(Health\s+and\s+)?(Clinical|Care)\s+Excellence|National\s+Institute\s+for\s+Health\s+and\s+Care\s+Excellence)\b[^.;]{0,60}?\b([Cc]hecklists?|[Qq]uality\s+[Aa]ppraisal|[Aa]ppraisal\s+[Gg]uidance|[Mm]ethodology\s+[Cc]hecklist|[Qq]uality\s+[Aa]ssessment)\b`
    - `\b([Cc]hecklists?|[Qq]uality\s+[Aa]ppraisal|[Aa]ppraisal\s+[Gg]uidance|[Mm]ethodology\s+[Cc]hecklist|[Qq]uality\s+[Aa]ssessment)\b[^.;]{0,60}?\b(NICE|National\s+Institute\s+for\s+(Health\s+and\s+)?(Clinical|Care)\s+Excellence)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**EPPI-Centre criteria**: only near quality words: "registered with the EPPI-Centre" is not appraisal

- Matches (case ignored):
  - Any of:
    - `\bEPPI[-\s]?Centre\b[^.;]{0,40}?\b(quality|criteria|apprais\w*|tool|checklist|framework\s+for\s+(the\s+)?(validity|quality))`
    - `\b(quality|criteria|apprais\w*|tool|checklist)\b[^.;]{0,40}?\bEPPI[-\s]?Centre\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Spencer et al. (Quality in qualitative evaluation)**

- Matches (case ignored):
  - Any of:
    - `\bQuality\s+in\s+Qualitative\s+Evaluation`
    - `\bSpencer\s+(et\s+al|and|&)\s*\.?\s*\(?\s*2003`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bQuality\s+in\s+qualitative\s+evaluation`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Walsh & Downe**

- Matches (case ignored):
  - phrase `Walsh and/& Downe` = `\bWalsh[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Downe\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bAppraising\s+the\s+quality\s+of\s+qualitative\s+research`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Weight of Evidence (Gough)**

- Matches (case matters):
  - Any of (0.12.0: case matters for "WoE" (not the word "woe")):
    - `\b[Ww]eight\s+of\s+[Ee]vidence\b`
    - `\bWoE\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\b[Ww]eight\s+of\s+evidence:\s+a\s+framework\s+for\s+the\s+appraisal`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Mays & Pope**

- Matches (case ignored):
  - phrase `Mays and/& Pope` = `\bMays[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Pope\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - Any of:
    - `\bAssessing\s+quality\s+in\s+qualitative\s+research`
    - `\bQualitative\s+research\s+in\s+health\s+care:\s+assessing\s+quality`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Other cited criteria**: Any other source: an appraisal word, then criteria / checklist / tool ..., then a citation or a named author ("an adaptation of quality criteria [26,30]", "criteria established by Mays and Pope", "the 12 criteria suggested by Thomas and Harden [34]") A superscript citation glued to a word in a PDF ("checklist for qualitative studies18 was used") counts like "[18]", but not "Fig.1", "Table2", "Stage2", "Phase2", "Step2" (0.1.0)

- Matches (case matters):
  - `\b([Qq]uality|QUALITY|[Aa]pprais\w*|[Rr]igou?r|[Vv]alidity)\b[^.;]{0,60}?\b([Cc]riteria|[Cc]hecklists?|[Tt]ools?|[Ff]rameworks?|[Ss]cales?|[Ii]nstruments?|[Pp]rompts?|[Gg]uidelines?|[Ss]tandards?)\b[^;]{0,60}?(\[\d|\b(?![Ff]igs?\.?\d|[Tt]ables?\d|[Ss]tages?\d|[Pp]hases?\d|[Ss]teps?\d)[A-Za-z]*[a-z]{2}[.,]?\d{1,3}(?:[,\u2013-]\d{1,3})*(?=[\s.,;:)]|$)|\(\s*[A-Z][\w\u2019'-]+[^()]{0,40}?\d{4}|\b(by|of|from)\s+[A-Z][\w\u2019'-]+(\s+(et\s+al|and|&)|\s*\[\d))`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Long et al. (HCPRDU)**

- Matches (case ignored):
  - phrase `HCPRDU` = `\bHCPRDU\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bHCPRDU\s+evaluation\s+tool`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Letts et al.**: tools that were missed

- Matches (case ignored):
  - phrase `Letts` = `\bLetts\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bGuidelines\s+for\s+critical\s+review\s+form:?\s+qualitative\s+studies`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**GATE**

- Matches (case matters):
  - Any of:
    - `\bGATE\s+(checklists?|frame|tool)\b`
    - `\bGraphic(al)?\s+Appraisal\s+Tool\s+for\s+Epidemiolog\w*\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bThe\s+GATE\s+frame`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**EPHPP**

- Matches (case ignored):
  - phrase `EPHPP` = `\bEPHPP\b`
  - phrase `Effective Public Health Practice Project` = `\bEffective[\s\-\u2010\u2011\u2013]+Public[\s\-\u2010\u2011\u2013]+Health[\s\-\u2010\u2011\u2013]+Practice[\s\-\u2010\u2011\u2013]+Project\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Malterud**

- Matches (case ignored):
  - Any of:
    - `\bMalterud\W{0,3}s?\b[^.;]{0,40}?\b(checklist|criteria|guidelines)\b`
    - `\b(checklist|criteria|guidelines)\b[^.;]{0,30}?\bMalterud\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**QuaRT**

- Matches (case matters):
  - phrase `QuaRT` = `\bQuaRT\b`
  - phrase `Quality of Reporting Tool` = `\bQuality[\s\-\u2010\u2011\u2013]+of[\s\-\u2010\u2011\u2013]+Reporting[\s\-\u2010\u2011\u2013]+Tool\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**RAMESES**

- Matches (case ignored):
  - phrase `RAMESES` = `\bRAMESES\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Parry & Land**

- Matches (case ignored):
  - phrase `Parry and/& Land` = `\bParry[\s\-\u2010\u2011\u2013]+(?:and|\&)[\s\-\u2010\u2011\u2013]+Land\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Cochrane checklist or tool**

- Matches (case ignored):
  - `\bCochrane\b[^.;]{0,60}?\b(checklists?|risk\s+of\s+bias\s+(assessment\s+)?tool|appraisal\s+tool)\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**AMSTAR**: external review (0.1.0): tools for quantitative studies and for included reviews, found in unannotated 2016-2020 papers

- Matches (case matters):
  - `\bAMSTAR(\s*-?\s*2)?\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Newcastle-Ottawa Scale**

- Matches (case matters):
  - phrase `Newcastle Ottawa` = `\bNewcastle[\s\-\u2010\u2011\u2013]+Ottawa\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Newcastle-Ottawa Scale**: "NOS" alone also means "not otherwise specified": only near words of appraisal (idea tried)

- Matches (case matters):
  - phrase `NOS` = `\bNOS\b`
- Counted only if the sentence, the sentences around it or the heading have:
  - Any of:
    - `\b[Qq]uality\b`
    - `\b[Aa]pprais\w*\b`
    - `\b[Ss]cale\b`
    - `\b[Bb]ias\b`
    - `\b[Ss]cores?\b`
    - `\b[Ss]tars?\b`
    - `\b[Aa]ssess\w*\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**QATSDD**

- Matches (case ignored):
  - phrase `QATSDD` = `\bQATSDD\b`
  - phrase `Quality Assessment Tool for Studies with/of Diverse Designs` = `\bQuality[\s\-\u2010\u2011\u2013]+Assessment[\s\-\u2010\u2011\u2013]+Tool[\s\-\u2010\u2011\u2013]+for[\s\-\u2010\u2011\u2013]+Studies[\s\-\u2010\u2011\u2013]+(?:with|of)[\s\-\u2010\u2011\u2013]+Diverse[\s\-\u2010\u2011\u2013]+Designs\b`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

**Dixon-Woods et al. prompts**

- Matches (case ignored):
  - `\bDixon-?Woods\b[^.;]{0,30}?\b2004\b`
- Also a citation of the reference-list entry that matches (numbered references; author-year XML):
  - `\bThe\s+problem\s+of\s+appraising\s+qualitative\s+research`
- Negation: a negation near the match leaves the row out (see `negation_pattern`).

## Other use words

Words that decide no item themselves but change the use of a tool (or the stage of a check).

### `tool_uses`: `import_findings`

Taking the findings (or the text) of the studies into a tool names no step by itself: the step comes from the sentences around it (coding there: analysis, use_basis context); otherwise analysis too (default_use below; other steps around it do not count). The phrase also hides the use words inside it ("extracted verbatim and imported into NVivo" is not data extraction).

- Kind: neutral.
- Preferred step in the sentences around it: `analysis`.
- Otherwise (other steps around it do not count): `analysis`.
- Use words (`tool_uses`), any of:
  - `\b(findings|results|quot(es|ations)|(?<!full[\s-])text|themes|interpretations|these|they)\b[^.;]{0,120}?\b(were|was)\s+(then\s+)?[^.;]{0,50}?\b(imported|entered|transferred|uploaded|loaded|copied|inputted|input)\s+(\w+\s+){0,2}(into|in|to|onto)\b`

### `tool_uses`: `extract_findings`

findings "extracted into" a tool, or "extracted data from the results sections into ...": analysis if coding is named around it, otherwise data extraction (default_use)

- Kind: neutral.
- Preferred step in the sentences around it: `analysis`.
- Otherwise (other steps around it do not count): `data_extraction`.
- Use words (`tool_uses`), any of:
  - `\b(findings|results|quot(es|ations)|(?<!full[\s-])text|themes|interpretations|these\s+data)\b[^.;]{0,120}?\b(were|was)\s+(then\s+)?([\w-]+\s+){0,3}(extracted|exported)\s+(\w+\s+){0,2}(into|in|to|onto|using|with)\b`
  - `\b(extract|export)\w*\s+[^.;]{0,50}?\b(findings|results|quot\w+|text|themes)\b[^.;]{0,80}?\b(into|onto)\b`

### `tool_uses`: `import_full_texts`

full texts imported into software name no step by themselves ("Full-text PDFs were imported into NVivo and coded"): analysis if coding is named around them, otherwise screening

- Kind: neutral.
- Preferred step in the sentences around it: `analysis`.
- Otherwise (other steps around it do not count): `screening`.
- Use words (`tool_uses`), any of:
  - `\b(full[\s-]?texts?|(all\s+)?(selected|included)\s+(articles|papers|studies|publications))\b[^.;]{0,80}?\b(were|was)\s+(then\s+)?([\w-]+\s+){0,2}(imported|uploaded|entered|loaded)\s+(in)?to\b`

### `tool_uses`: `time_phrase`

"After data extraction, ..." at the start of a sentence says when, not what the tool did

- Kind: neutral.
- Use words (`tool_uses`), any of:
  - `^\W*(after|following|once)\s+(the\s+)?(data\s+extraction|extraction|screening|quality\s+appraisal|appraisal)\b`

### `tool_uses`: `purpose_phrase`

A purpose named after a thing ("categories relevant to data synthesis", "fields to inform the analysis") says what the thing is for, not what the tool did (idea tried)

- Kind: neutral.
- Use words (`tool_uses`), any of:
  - `\b(relevant\s+(to|for)|for\s+the\s+purposes?\s+of|to\s+inform|needed\s+for|useful\s+for)\s+(the\s+)?(later\s+|subsequent\s+)?(data\s+)?(synthes\w+|analys\w+)\b`

## General rules

These apply to every item.

### `items`

the items file made for this profile (annotation/items_ts.yaml); batch and rulebook use it when --items is not given

Value: `items_ts.yaml`

### `stages_as_items`

Write a row for each sentence that reports a stage (dimension "stages")

Value: `True`

### `include_parts`

Keep hits only from these parts of a paper. Parts: abstract, keywords, introduction, methods, results, discussion, back_matter, references, tables_figures, unknown (before the first common heading). Text files with one sentence per line have no parts and are not filtered.

Value: `methods`, `unknown`

### `dimension_sections`

Also keep hits of a dimension in sections whose title matches its pattern, whatever the part: checking by several people is often reported only in the authors' contributions ("AB and CD screened the studies independently"), more so with CRediT statements. Also numbered ("5. Authors' contributions"), "CRediT author statement" and "Author roles". Not "Contributor information" (affiliations).

- `checking`, any of:
  - `^(\d+(\.\d+)*\.?\s*\|?\s*)?\W*(authors?[\x27\u2019]?s?[\x27\u2019]?\s+(contributions?|roles?)|contributions?\s+of\s+(the\s+)?authors?|contributorship|credit\s+author(ship)?)\b`

### `include_cited_floats`

Also keep hits in figures (or tables) that a kept sentence cites ("see Figure 1"). Tables are left out here: tables cited from the Methods often list the included studies and the tools those studies used.

Value: `figure`

### `ordinal_context`

Ordinal words (e.g. "step 1") count only when the same sentence has one of these words Not "synthesis", and not "thematic" in "thematic synthesis" (the name of the whole method): "Stage 2 (focused synthesis)" and "In the third stage, we performed a thematic synthesis" name the review's own stages, not the stages of thematic synthesis "the first stage of (the) synthesis / analysis" still counts

Any of:

- `\b(cod(e|es|ed|ing)|themes?|thematic(?!\s+synthes))\b`
- `\b(stage|step|phase)\s+(\w+\s+)?of\s+(the\s+)?(data\s+|thematic\s+)?(synthes\w*|analys\w*)`

### `ordinal_unless`

An ordinal that names a set of studies ("the 33 papers included in Stage 2") is not a stage of the analysis

Any of:

- `\b(included|identified|selected|retained)\s+(in|at|during)\s+(the\s+)?((first|second|third)\s+)?(stage|phase|step)\b`

### `scope_rules`

- `lookback_sentences`: `2`
- `lookahead_sentences`: `1`
- `allow_heading_scope`: `True`
- `clause_delimiters`: `;`, `, whereas `, `, while `, `, and then `, ` and then `, ` followed by `
- `use_coordinators` (One tool, several steps: a tool gets all the steps in its clause only if the step words are joined by one of these words, at most coordination_window words apart, with the tool name not between them ("duplicates were removed prior to screening using Covidence"). Steps that are not joined ("Extracted data were coded in NVivo", "Full-text articles were imported into NVivo for synthesis") give the nearest step.): `\band\b`, `\bor\b`, `\bas\s+well\s+as\b`, `\bbefore\b`, `\bprior\s+to\b`, `\bthen\b`, `\bplus\b`, `&`, `,`
- `coordination_window`: `8`
- `agent_breaks` (A phrase that says who did a step, between two step words: they are not joined ("Records were screened by one reviewer and coded in NVivo": NVivo is analysis only; "screened by one author and coded independently by two authors": independent analysis only)), any of:
  - `\bby\s+(one|a|an|the|two|three|four|both|all|each|another|other|a\s+single|a\s+second|the\s+first|the\s+second|a\s+third)\s+(\w+\s+)?(reviewers?|authors?|researchers?|coders?|raters?|investigators?|assessors?|team\s+members?|members\s+of\s+the\s+team)\b`
- `negation_window` (A negation word counts only if at most this many words separate it from the match ("whether or not a finding ... translates" does not negate a citation at the end of the sentence; "no new codes" does not negate "line-by-line coding" earlier in the clause).): `5`
- `bracket_isolates_negation` (A match inside round or square brackets is negated only by a word inside them: "Texts were coded until no new codes were derived (Braun & Clarke, 2006)" does not negate the citation. Set to false where a negated sentence names its subject in brackets ("Heterogeneity was not assessed (I2)"); then the clause around the brackets counts too.): `True`
- `bracket_keeps_clause` (A clause delimiter inside round or square brackets ends the clause here. Set to true where statistics are given in brackets ("(I2 = 48%; 95% CI 20 to 70)"); in this profile it changed one tool use for the worse on the check sets and fixed nothing.): `False`
- `negation_breaks` (A negation word does not reach past these, if the text on both sides is a clause (has a word in negation_break_clause): "Grey literature was not searched, and EndNote was used" (EndNote not negated); "We did not use NVivo, Atlas.ti, and MAXQDA" (all negated). Separate from clause_delimiters, so the use of a tool does not change. " and " without a comma: "No language limits were applied and Covidence was used" (no cell changed on the check sets).): `, and `, `, but `, `, so `, ` and `
- `negation_break_clause`, any of:
  - `\bwas\b`
  - `\bwere\b`
  - `\bis\b`
  - `\bare\b`
  - `\bbeen\b`
  - `\bhad\b`
  - `\bhas\b`
  - `\bhave\b`
  - `\bdid\b`
  - `\bdoes\b`
  - `\bdo\b`
  - `\bcould\b`
  - `\bwould\b`
  - `\bwill\b`
  - `\bshould\b`
  - `\bcan\b`
  - `\bmay\b`
  - `\bmight\b`
  - `\bmust\b`
  - `\bwe\b`
  - `\bthey\b`
  - `\bit\b`
  - `\b\w{3,}ed\b`
- `generic_window` (A generic use word ("support", "facilitate") followed by a specific one within this many words counts as that specific use ("to support the analysis" is analysis). See tool_uses.): `2`

### `tool_definition_pattern`

A sentence that says what a software package is designed to do, not what the review used it for ("EROS is a web-based software designed specifically to help ... and incorporating quality assessment"): no tool rows from it

Any of:

- `\bis\s+a\s+(?:web-based\s+|free\s+|online\s+)?(?:[\w-]+\s+){0,2}(?:software|program|programme|tool|platform)\s+(?:designed|developed|created|built)\b`

### `use_dimensions`

What a tool was used for. For each tool hit, the nearest of these words decides the use: first in the same clause, then the same sentence, then the sentences around it, then the section heading. If two uses are equally near, the use is "unassigned" (the tool cannot decide). If no use word is found at all, the use is "unspecified" (the paper does not say). The use_basis column says where the use came from: stated, context, unspecified or conflict. Only dimensions in use_dimensions get a use.

Value: `tools`, `checking`

### `use_vocabularies`

A dimension can take its use from its own word list instead of tool_uses: checking by several people is placed at the selection or the analysis stage (items_ts.yaml)

- `checking`: `checking_stages`

### `use_heading_first`

Word lists whose section heading comes before the sentences around the hit (stages of the review are usually the section headings)

Value: `checking_stages`

### `negation_pattern`

If this appears in the same clause as a match, mark "negation suspected" ("not only ... but also" is not a negation)

Any of:

- `\bnot(?!\s+only\b)\b`
- `\bno\b`
- `\bnever\b`
- `\bwithout\b`
- `\bneither\b`
- `\bnor\b`
- `\brather\s+than\b`
- `\binstead\s+of\b`

### `negation_following_only`

These negate only what comes after them ("on paper rather than using software": "on paper" is not negated)

Value: `(rather\s+than|instead\s+of)`

### `negation_after_needs`

A negation word after the match counts only right after one of these words ("NVivo was not used"), not in "concepts not found in any single study" or "coded by hand and no software was used"

Any of:

- `\b(was|were|is|are|be|been|being|did|does|do|had|has|have|could|would|will|should|can|may|might)\s+$`
