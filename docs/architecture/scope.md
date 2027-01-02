# Decisions on scope

What the bundled profile counts. Rules that put such
decisions into code are in [matching.md](matching.md). The decisions for the three profiles that the
tests use are in [tests/profiles/README.md](../../tests/profiles/README.md).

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
