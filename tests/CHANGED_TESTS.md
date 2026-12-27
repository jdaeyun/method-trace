# Changed tests

A test says what the tool should do. When one fails, the code is fixed,
not the test. This list has every test, test case and measure
(`evaluation/`, `annotation/compare.py`) that was changed or taken out
after it was written, with the reason. `python tests/compare_tests.py
origin/main` finds them and prints the lines to add; a pull request
fails without them. The rules are in
[development.md](../docs/architecture/development.md#changing-a-test).

A reason says one of these, and what it rests on:

- **behaviour**: the tool is meant to do something else now; say what,
  and where it is written down (CHANGELOG.md, docs/).
- **wrong test**: the expected value or the input was a mistake; say how
  the right one was found without running the tool (counted by hand, a
  formula, a definition).
- **same meaning**: renamed, moved into a helper, stricter.

## Unreleased

- `test_pdf_quality.py: a normal PDF has no reason`:
  behaviour: the columns, the file and the functions of the checks of PDFs
  have other names (`qc` ok / check is `reading` ok / note, `qc_reasons` is
  `reading_notes`, `qc_review.csv` is `reading_notes.csv`; CHANGELOG.md,
  README.md). Inputs and expected results are the same but for these names.
- `test_pdf_quality.py: no text at all: one reason`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: private-use and control characters: garbled`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: characters without a Unicode map`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: few common English words: not in English?`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: shifted common words: garbled`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: a short text is not checked for its language`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: half the pages are pictures: scanned pages`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: little text a page`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: tables not rebuilt count only when the profile reads tables`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: doubtful tables: half of them, only when the profile reads tables`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: ... tables without a grid are named as such`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: lost signs count only when the profile reads tables`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: one failed table is not enough`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: text PDF: ok`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: the row has every QC column`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: a PDF that says it is tagged, which is no reason to check it`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: shifted text: garbled reason`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: scanned PDF: check`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: PDF with little text: check`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: papers.csv has the QC columns`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: papers.csv: QC for each PDF`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: qc_review.csv lists the PDFs to check`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_pdf_quality.py: papers to check are still in the paper x item table`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `test_tables.py: doubts: tables.csv says why, papers.csv counts the tables`:
  behaviour: only the names, as in the entry above on "a normal PDF has no
  reason".
- `compare_tests.py: changed`: wrong test: of two checks with the same text, a
  changed one could take the pair of an unchanged one that stands elsewhere, and
  the list then named two statements that belong to neither. Now the unchanged
  ones find their pairs first, as the docstring says ("statements of old that new
  does not have"). Still every changed check is in the list; a new check in
  `test_tests.py` has the case.
- `test_tables.py: other headings under them: nothing repeats, nothing is widened`:
  behaviour: with "n | % | n | mean" under "Men" and "Women", each of the two
  headings now takes its two named columns (CHANGELOG.md, "headings over
  several columns take all the columns that are named under them";
  `shared_spans`). That input has a check of its own with the new result; this
  check now leaves the last column without a name.
- `test_pdf.py: a running head is one, with the page number on either side`: same
  meaning: `repeated_test` was a second copy of the code that reads papers and
  only this test called it. It is now the function that `read_pages_and_floats`
  uses, which takes the result of `repeated_lines`.
- `test_pdf_signs.py: sign_pdf`: same meaning: the made-up PDF can have a second
  page (`later`), for the new checks; without it the file is as before.
- `test_pdf_signs.py: read`: same meaning: takes the page to read; page 1 as
  before without it.
- `test_tables.py: ... not with the space that all words have between them`:
  behaviour: two decimals one word space apart are two cells now, whatever the
  space (CHANGELOG.md, "the form of the numbers"; `number_ends`). They have a
  check of their own. This check is about the space, so its texts are words.
- `test_tables.py: ... but not two such headings: rows of text have chance gaps too`:
  behaviour: numbers side by side in four lines are two columns now
  (CHANGELOG.md, "the form of the numbers"; `beside_values`), with a check of
  their own. This check is about rows of text, as its name says; its input had
  numbers and now has words of the same length at the same places.
- `test_tables.py: captionless table: bold header rows read (the text page is passed on)`:
  behaviour: "Count" / "(n)" is one header cell now (CHANGELOG.md, "PDF
  tables"), as the XML of the development papers has such headings. The
  check looked at the number of header rows; it now looks at the three
  headings with their words, which still needs both bold lines.
- `test_map.py: phi legend: the hatched box follows the scale`: same meaning,
  stricter: the distance is 80 (one label's width), as `map_svg.py` draws it;
  the limit was raised from under 80 to under 100 when the test failed at
  exactly 80.
- `test_map.py: ppi: one unjudged paper still adds the tool's variance`: same
  meaning, stricter: it accepted "lambda is 0, or the interval has a width",
  which is always true; the variance is now worked out in the test from the
  formula in docs/statistics.md.
- `test_map.py: dsl --strata: sample_prob of each year`: same meaning,
  stricter: it accepted the value as text or as a number; one form is left (10
  judged of 30 papers, 0.333333).
- `test_pdf_quality.py: letters shifted by three: shifted words counted`: same
  meaning, stricter: the made-up text has no common English word as it
  stands, and `shifted_words` is 1.0 by its definition then, not only "at
  least 1".
- `test_tables.py: a header on a coloured band ends where the colour ends`:
  same meaning, stricter: it accepted a header of two rows or of one joined
  row; the two lines of the header are one heading ("Town (name)"), as in the
  other header tests.
- `test_xml.py: all_parts keeps the others`: same meaning, stricter: the parts
  that are kept are named, instead of "more rows than before".
- `test_xml.py: TeX becomes plain text`: wrong test: the expected value had
  been set to what the code gave ("I2 ≥50%"). The formula reads "I2 ≥ 50%";
  the code was fixed.
- `test_matcher.py: how the cases are judged`: same meaning, more can be said:
  `negation` in cases.yaml may name the items that are negated. A case that
  needed this was taken out in December 2026 when it failed; it is back.
- `test_tables.py: no bold rows: the first row is the header`: behaviour: the
  table's second row ("Mean | SD" over two columns of numbers) is a header row
  by what it holds, bold or not (`is_header_row`,
  docs/architecture/tables-and-values.md, CHANGELOG.md). That the first row is
  the header when nothing else tells is still checked by "no rule: the first
  row is the header".
- `tables_vs_xml.py: compare`: more is measured, nothing else counts
  differently: whether the grid of each table is right whatever is a heading
  (`same_grid`), and how many tables of each kind have a `table_check`. The
  counts of cells are the same as before on the same runs.
- `test_pdf_signs.py: sign_pdf`: the maker of the test PDF can do more
  (another font program, content before the lines, all in a form). Without
  the new arguments it writes the same PDF, and the checks that were there
  are unchanged.
- `test_pdf.py: cut_of`: same meaning: the helper takes one more argument,
  whether a paragraph may start on the line (True, as before, when it is not
  given), because a bold heading without a stop is only split off there.
- `test_tables.py: spanned`: same meaning: the tagged table of these checks was
  a header row alone, so it had fewer columns than the grid. It now has a row
  of values with as many columns as the grid (or with another number, in the
  new check). The expected values are the same.
- `test_cli.py: all modules import as a package`: behaviour: there are new
  modules, `pdf_shapes` and `parse`, and the check lists every module.
- `compare.py: pair_errors`: behaviour: `pair_errors` itself is as before. The
  line is in `reference_table`, which also writes the items without `match`
  (CHANGELOG.md). They have no tool value, so no count or measure uses them.
