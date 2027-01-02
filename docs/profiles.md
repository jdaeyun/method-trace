# Profiles: which rules are used, and how to write them

A profile is a YAML file with the rules for a set of items. A profile can be named
(`transparency`, `thematic_synthesis`, `cerqual`, `target_trial_emulation`: the bundled
ones; `methodtrace profiles` lists them, `methodtrace items` the items files) or given
as a YAML file.

## The bundled profiles

| Profile | `--items` name | Status | Parts read | Rule book |
|---|---|---|---|---|
| `transparency` | `items_transparency` (default) | the default profile; draft, tuned on a development sample, blind sample being labelled | the whole paper but title, keywords and references, back matter and front-matter statements included; figure captions (guidelines only) | [rulebook_transparency.md](rulebook_transparency.md) |
| `thematic_synthesis` | `items_ts` | on hold; tuned on 145 papers, not evaluated on new ones | Methods; authors' contributions (checking by several people); figures cited from the Methods | [rulebook_ts.md](rulebook_ts.md) |
| `cerqual` | `items_cerqual` | draft, on hold; not evaluated | the whole paper but the references, tables included; supplements with `--supplements` (levels and table names) | [rulebook_cerqual.md](rulebook_cerqual.md) |
| `target_trial_emulation` | `items_tte` | draft, on hold | Methods; figures and tables cited from the Methods; data / code availability sections | [rulebook_tte.md](rulebook_tte.md) |

**Transparency** (the default profile; draft): indicators in the whole
paper, not tied to one method or field (though tuned on papers from
PubMed Central only): a competing-interests statement, funding received,
registration, data shared, code shared, and a reporting guideline
followed, each about the paper's own study. It reads the back matter
and the statements kept in the front matter of the XML (funding,
author notes). Its word lists were written on a development sample and
have not been evaluated:

    methodtrace batch transparency papers/ --out results/

Its rule book is [rulebook_transparency.md](rulebook_transparency.md).

The two profiles for qualitative evidence syntheses that follow are **on
hold**. Whether their items are the right ones, and what counts as
reporting them, is a question for qualitative methodologists; until it is
settled their items may change and their counts should not be read as
measures of good reporting. They stay in the
package because they can still be run, and as examples of how a profile is
written.

**Thematic synthesis** (Thomas & Harden 2008; on hold): how qualitative evidence
syntheses that use thematic synthesis report their methods (tools and
what they were used for, the three stages, checking by several people,
citations, markers of the analysis approach). The rules are in a YAML
profile and `annotation/items_ts.yaml` (bundled name `items_ts`, which
`batch` and `rulebook` use for this profile); to read them, see the
[rule book](rulebook_ts.md): for each item, the definition a person
uses next to what the tool counts (its patterns split into their
alternatives, its conditions, and the notes on why). It is made from the
two files (`methodtrace rulebook`), so it always shows the rules in use;
make it again after changing them:

    methodtrace rulebook thematic_synthesis --out docs/rulebook_ts.md

**GRADE-CERQual** (draft, on hold): how a qualitative evidence synthesis
reports its GRADE-CERQual assessments, mostly in the exact words of the
guidance (Lewin et al. 2015; the Implementation Science series, 2018).
The items follow the reporting questions of Wainwright et al. (2023,
Health Research Policy and Systems 21:77): the approach named (and in
the title or abstract), the guidance cited, "confidence" used, the four
components, the four levels of concern and of confidence, and the
Summary of Qualitative Findings and Evidence Profile tables named; two
signals for a person (CERQual named under quality appraisal; coherence
described as consistency across studies). It reads the whole paper but
the references, tables included, and counts a word also in a negative
sentence ("no or very minor concerns" is a level). Not evaluated:

    methodtrace batch cerqual papers/ --out results/ --supplements supplements/

Its rule book is [rulebook_cerqual.md](rulebook_cerqual.md).

**Target trial emulation** (draft), for observational
studies that emulate a target trial. It counts what the Methods report
of the trial protocol (eligibility, treatment strategies, assignment,
start and end of follow-up, outcomes, causal contrast, analysis) and a
few design and transparency items, and it also reads tables that the
Methods cite (the protocol is often given as a table). Its word lists
have not been evaluated. The profile names its own items file
(`annotation/items_tte.yaml`), which `batch` and `rulebook` use when
`--items` is not given:

    methodtrace batch target_trial_emulation papers/ --out results/

Its rule book is [rulebook_tte.md](rulebook_tte.md).
This profile is on hold: its evaluation waits.

## Which items file a command uses

`batch` and `rulebook` take the
items file the profile names, and `batch` records it in `papers.csv`
(column `items_file`). `export`, `map` (the `papers.csv` next to the
table) and `compare` (with `--papers`) then use the recorded one when
`--items` is not given, and warn when `--items` names another.
So do `workbook` and `annotate` with `--from-batch`. With papers named they know of no
batch run, nor does `upgrade-workbook` with a workbook: for a
profile other than transparency give them `--items items_ts`,
`--items items_cerqual` or `--items items_tte` (see the table above).
A file of `annotate` says which items file it was started with, and `annotate`, `agree` and
`upgrade-workbook` use that one.
Without a recorded file and without `--items`, every command uses
`items_transparency.yaml` (the default profile).

## Which hits count for an item

The items and the hits that count for each are in the profile's items
file (`match`; `annotation/items_transparency.yaml` for the default
profile, `annotation/items_ts.yaml` for thematic synthesis; `--items`
takes another file or a bundled name such as `items_tte`; an items file that
does not fit the profile is refused). An item is found if at least
one hit matches it and is not marked as a possible negation. This is the
rule used to compare the tool with the reference standard
(`methodtrace compare` uses the same code, `src/judge.py`), so the
measured error of each item applies to the paper x item table. Items without a
`match` (draft items) are left to a person and are not in the table. A
`match` can also name `parts` (`parts: [results]`): then only hits from
those parts of the paper count, so an analysis planned in the Methods
and one carried out in the Results can be two items (the profile's
`include_parts` must keep those parts). A PDF and an XML of the same paper get the same id: run them
in separate batches.

## Writing rules as phrases

Rules can also be written as phrases instead of regular expressions.
An entry of the profile lists them under `phrases` (and `unless_phrases`,
`near_phrases`; `phrases` in stages and in the use word lists); they
are turned into patterns when the profile is read:

    - name: Card sorting
      phrases: ["card sort*", "[the] pile sort*"]
      unless_phrases: ["card sort* ... survey"]

In a phrase, a space stands for spaces or hyphens ("line by line" also
finds "line-by-line"), `cod*` for any ending (code, codes, coding),
`screened/screening` for either word, `[the]` for a word that may be
missing, and `...` for up to 5 words between (`...2` for up to 2), in
the same sentence. A phrase starts and ends at a word edge. Try phrases
before adding them:

    methodtrace phrase "card sort*" "[the] pile sort*" --try "We used card sorting."

To see what a whole profile makes of a sentence, and why an entry whose words are there gives no hit (`unless`,
a missing word near it, the part of the paper), or which word negates it:

    methodtrace phrase --profile my_profile.yaml --try "No card sorting was done." --part methods

`--part` and `--section` say where the sentence stands; some entries look only there.

The thematic synthesis profile writes its plain names, stage words and use words
as phrases; rules with context, look-behinds or versions stay regular
expressions. A rule rewritten as phrases is a change to the rules,
checked like any other.

## What the reader and the matcher do in detail

What they try to do; each step can go wrong, and
how often has not been measured on new papers. The examples of words (tools,
stages, checking) come from the thematic synthesis profile, which uses
most of these options.

- Read the text of one paper and split it into sentences: a PDF (with page
  numbers) or a JATS XML file (as from PubMed Central; sections come from
  the XML's own tags)
- Search the sentences with a YAML profile: tools, guidelines, citations,
  outputs, and the stages of the method (in the wordings the profile
  lists, and, as separate items, named in the original words of Thomas & Harden:
  "line-by-line coding", "descriptive themes", "analytical themes")
- Suggest what each tool was used for (reference management, screening,
  data extraction, quality appraisal, analysis, record keeping such as an
  audit trail or a reflexive journal). `unspecified` means the
  paper does not say ("Data were managed in NVivo"); `unassigned` means the
  tool cannot decide. The `use_basis` column says where the use came from:
  `stated` (in the same sentence), `context` (heading or nearby sentences),
  `unspecified`, or `conflict`
- Find checking by several people (independent work, checking by a
  second person, discussion, a third person who settles disagreements,
  agreement statistics), with the stage it belongs to (selection or
  analysis), and markers of the analysis approach ("themes emerged",
  inductive analysis, going beyond the primary studies, reflexivity)
- Keep only hits in the Methods part of the paper (change this with
  `include_parts` in the profile, or keep all with `--all-parts`); the
  thematic synthesis profile also reads the authors' contributions for
  checking by several people (`dimension_sections`)
- Suggest the analysis stage for each hit, or `unassigned` when it cannot decide
- Mark hits that may be negated (for example, "NVivo was not used")
- Keep two sentences before and after each hit as context
- Find the part (Introduction, Methods, ...) and section of each sentence
  from lines that look like headings, numbered ("2 | METHODS") or not
- In PDFs, look for tables, figures and their captions from the layout of the
  page (character boxes, sizes, drawings) and take them out of the
  running text, as in XML: table rows and text inside figures go to
  `tables_figures` under their caption, so that a table of included
  studies gives no Methods hits, and a figure cited from the Methods is kept
- In PDFs, use fonts to tell headings from text: a numbered list item or
  the start of a sentence set in the running-text font is not a heading,
  and a heading over two lines is joined
- Write a CSV file with empty columns for your own judgement and notes
- Run many papers at once and write a paper x item table: for each paper
  and item, whether the tool found the item (1 / 0), with the evidence
  sentences in a long table next to it

The paper x item table says what the tool found; which items
can be counted as "reported" without a person's check depends on each
item's measured error, which has not been measured on new papers yet.
