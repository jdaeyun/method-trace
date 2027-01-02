# Profiles: which rules are used, and how to write them

A profile is a YAML file with the rules for a set of items. Name the bundled one (`transparency`;
`methodtrace profiles` lists what is bundled, `methodtrace items` the items files), or give a YAML file of your own.

## The bundled profile

| Profile | `--items` name | Status | Parts read | Rule book |
|---|---|---|---|---|
| `transparency` | `items_transparency` | the default profile; draft, tuned on a development sample, blind sample being labelled | the whole paper but title, keywords and references, back matter and front-matter statements included; figure captions (guidelines only) | [rulebook_transparency.md](rulebook_transparency.md) |

**Transparency** (the default profile; draft): indicators in the whole
paper, not tied to one method or field (though tuned on papers from
PubMed Central only): a competing-interests statement, funding received,
registration, data shared, code shared, and a reporting guideline
followed, each about the paper's own study. It reads the back matter
and the statements kept in the front matter of the XML (funding,
author notes). Its word lists were written on a development sample and
have not been evaluated:

    methodtrace batch transparency papers/ --out results/

Its rule book is [rulebook_transparency.md](rulebook_transparency.md): for each item, the definition a person
uses next to what the tool counts (its patterns split into their
alternatives, its conditions, and the notes on why). It is made from the profile and its items file, so it
always shows the rules in use.

## Your own profile

You need two YAML files: the profile, with the words to look for, and an items file, with the definition
a person uses for each item and the hits that count for it. [examples/i2/](../examples/i2/README.md) is a small profile to begin
with: one yes / no item and one number (the I² of meta-analyses), with five made-up papers. It is an example, and was never evaluated.

1. Copy the two YAML files of the example, or [transparency.yaml](../config/profiles/transparency.yaml) and
   [items_transparency.yaml](../annotation/items_transparency.yaml), into one folder, under other names.
2. Write the name of the items file in the profile (`items: my_items.yaml`). It is looked for beside the profile
   first, then among the bundled ones.
3. Write the definitions first, then the words ([as phrases](#writing-rules-as-phrases), if you can). If you do not write regular
   expressions, [an AI can write the rules](rules_with_ai.md), and you check them by their examples.
4. Try [your examples](rules_with_ai.md#what-check-tries-and-what-it-does-not) on it, run it, and make its rule book:

       methodtrace check my_profile.yaml
       methodtrace batch my_profile.yaml papers/ --out results/
       methodtrace rulebook my_profile.yaml --out my_rulebook.md

5. Write the words on some papers and measure on others, and correct the rates with a judged sample
   ([rates.md](rates.md)).

Three larger profiles, which the tests use, show the options for tools, stages, citations and tables:
[tests/profiles/](../tests/profiles/README.md). They are drafts that were never evaluated.

## Which items file a command uses

`batch` and `rulebook` take the
items file the profile names, and `batch` records it in `papers.csv`
(column `items_file`). `export`, `map` (the `papers.csv` next to the
table) and `compare` (with `--papers`) then use the recorded one when
`--items` is not given, and warn when `--items` names another.
So do `workbook` and `annotate` with `--from-batch`. With papers named they know of no
batch run, nor does `upgrade-workbook` with a workbook: for your own
profile give them `--items my_items.yaml`.
A file of `annotate` says which items file it was started with, and `annotate`, `agree` and
`upgrade-workbook` use that one.
Without a recorded file and without `--items`, every command uses
`items_transparency.yaml` (the default profile).

## Which hits count for an item

The items and the hits that count for each are in the profile's items
file (`match`; `annotation/items_transparency.yaml` for the default
profile; `--items` takes another file; an items file that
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

If you know the search syntax of Embase or Ovid: the phrases of a list are joined as with OR, `*` is the same, `unless_phrases` is a NOT and
`near_phrases` an AND. They look at one sentence and not at a whole record (`near_phrases` also at the title of the section and, if the
profile says so, at the sentences around it).

To see what a whole profile makes of a sentence, and why an entry whose words are there gives no hit (`unless`,
a missing word near it, the part of the paper), or which word negates it:

    methodtrace phrase --profile my_profile.yaml --try "No card sorting was done." --part methods

`--part` and `--section` say where the sentence stands; some entries look only there.

Plain names and words can be phrases; rules with context, look-behinds or versions are better written as regular
expressions. A rule rewritten as phrases is a change to the rules,
checked like any other.

## Long patterns

A long regular expression can be written as a list of its alternatives, one on a line, each with a comment above it. A piece that
stands in several patterns is written once under `shared_patterns`, and named in them as `{{name}}`:

    shared_patterns:
      # "on request", "upon reasonable request"
      on_request: '\b(up)?on\s+(reasonable\s+)?request\b'
      repositories: [Dryad, Zenodo, figshare]

    dimensions:
      data:
        - name: Data shared
          pattern: '\bdata\b.*\b({{repositories}})\b'
          unless:
            - '{{on_request}}'
            # "no data were made"
            - '\bno\s+data\b'

When the profile is read, a list becomes one pattern with `|` between its members and a name becomes its piece, so rewriting a pattern
in this way does not change what it finds. Every key that holds one pattern can be a list (`pattern`, `unless`, `near`, `sections`,
`not_sections`, `negation_pattern` ...); members of `patterns` lists, as in `tool_uses`, can name pieces. A piece can be a pattern
or a list, and can name other pieces.

Put a piece with several alternatives in brackets when something stands beside it, as `({{repositories}})` above. Without them the `|`
would cut the whole pattern in two, so the profile is refused with a message.

The comments go into the rule book (`methodtrace rulebook`). When a comment begins with an example in quotes, `methodtrace check` tries it on the
pattern below. `config/profiles/transparency.yaml` is written in this way.

## What the reader and the matcher do in detail

What they try to do; each step can go wrong, and
how often has not been measured on new papers. The examples of words (tools,
stages, checking) come from a profile for qualitative evidence syntheses
([tests/profiles/](../tests/profiles/README.md)), which uses most of these options.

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
  same profile also reads the authors' contributions for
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
