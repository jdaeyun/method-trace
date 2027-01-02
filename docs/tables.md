# Numbers from papers: tables.csv and values.csv

What `methodtrace batch` writes for your own analyses of the numbers that papers
report: every table cell (`--tables`), and the values that a profile names. The
other files of a batch run: [batch.md](batch.md#many-papers). The same tables as
JSON or Markdown: [parsed_papers.md](parsed_papers.md).

## Table cells: tables.csv

`tables.csv` (with `--tables`): one row per table cell of every
paper: table label, page, row, column, spans, role (`header`, `body`,
`note`), the column heading (header cells over the column, joined
with " / "), the row group (the names the row stands under: "Sex" for the
indented "Male"; a clue, since not every table shows where a group ends), the
row label (the first-column cell of the row; when it
is empty and two or more other cells are not, that of the row above,
unless that row is a label alone), the
cell text and the caption. Nothing in it is judged or counted: it is
for your own analyses (for example values such as I² taken from a
results table). XML tables come with their cells; PDF tables are
rebuilt from the positions of their text. By default
only tables with a caption ("Table 2 ...") on their page or between rules ([below](#tables-without-a-caption)) are found. The column `table_check` (also in
values.csv) says why a PDF table should be looked at by hand, such as
wide spaces inside its cells (columns not separated?); it is empty for
the others. It is a hint, not a guarantee: three fifths of the
tables with a wrong grid have no mark ([pdf_vs_xml.md](pdf_vs_xml.md)).

The column `table_level` (also in values.csv) sorts the PDF tables by how
easy their layout is to read, to help you decide which to check first:

| `table_level` | The table | What to do |
|---|---|---|
| `doubtful` | has a `table_check` | compare it with the PDF |
| `ordinary` | is neither of the other two | compare the values that you use |
| `clear` | has a plain layout: one or two header rows without results in them, a heading and a row label for each value, few empty cells | check a sample |

Tables with a `clear` layout are read wrongly less often than the others, but
some of them are wrong too, tables of text more often than tables of
numbers ([how often](pdf_vs_xml.md#tables)). The level is about the layout only: a lost sign or a wrong character does not
change it. It is empty for XML. A table in several parts has a level for each part.

`run.py --tables CELLS.csv` does the same for one paper.

`left`, `top`, `right` and `bottom` say where the table stands on its page:
the box of the whole table, the same for each of its cells, in points (1/72
inch) from the top left corner of the page as it is shown. They are empty for XML. To
compare tables with their pages, use the [viewer](batch.md#compare-the-tables-with-the-pdf).

How well PDF tables are rebuilt was compared with the XML of the same
papers, on 2000 research articles that no rule was written with
([pdf_vs_xml.md](pdf_vs_xml.md)): 99% of the tables were found; of the XML body
cells in them, 97% have a PDF cell with the same text and 85.9% also have
the same column heading and row label. A few papers lose signs (minus,
less than) in their table cells; check values taken from a
PDF against the PDF. Tables whose text is a picture are not read.

A raised number right after a number is written with "^": a 4 with footnote 1 is `4^1`, not 41, and 0.47 with footnotes 1
and 2 is `0.47^1,2`. This holds for PDF and XML. `values.csv` takes the number before the mark. A power of ten has the same
mark (`10^5`). Raised letters and signs are written without one (`7.1a`, `7.1*`), as is a raised number after a
word (`Elm2`). If the PDF or XML does not have the number raised, it cannot be told from the digits before it.

## Tables without a caption

PDF tables without a caption on their page (the part of a long
table carried over to the next page, or a table set between thin
rules) are found too, unless the profile says
`pdf_reading: {captionless_tables: false}`. At least three lines
between two or more horizontal rules (each at least 30% of the width
of the page's text) that are mostly not prose, with at least two
columns and two body rows, are taken as a table; numbered reference
lists, boxes and two columns of running text are not. A first line
starting with "Table N" is its label; else, at the top of a page
right after a table, it is labelled "Table N (continued)"; otherwise
"Table (no caption, page N)". When its caption stands under its last
part on a later page, it gets that caption. Page 1 is never searched.
With the option off, only the part of a table continued at the top of
the next page is found (between rules, or in letters smaller than the
running text).

## How tables are matched

How tables are matched is set in the profile with `table_text`.
`rows` (the default, used by the bundled profile) reads a table row by
row (XML) or line by line (PDF). `cells` matches one unit per body
cell, "row label | column heading: cell" ("Pain | I2: 30%"), so an
item named in the row label or the heading and its value in the
cell are seen together; the PDF units come from the rebuilt cells of `tables.csv`. Header rows and notes are units of their own, and a
first-column cell is a unit only when the rest of its row is empty
(a group row). The transparency profile does
not count hits in tables. A profile can count them in the tables
of the whole paper (`tables_figures` in `include_parts`), or only in those cited from the Methods (`include_cited_floats:
[figure, table]`). Hits
have the columns `table`, `row` and `col`: the table's label and,
for a cell, its row and column (with `rows`, the row of an XML table
and no column; a PDF table's lines give the table only). They are
empty for sentences in the text. An XML table without a label is
named "Table (no label: SECTION)" after the section it stands in,
numbered from the second one in a paper ("Table (no label 2:
SECTION)"); the same name is used in tables.csv and values.csv.

## Values: values.csv

`values.csv` (when the profile has `values`): numbers taken out of
the papers, one row per value, for your own analyses (the tool does
no statistics). Each entry in the profile's `values` names a value
(`name`), how it is written (`pattern` or `phrases`, e.g. I², I2,
I-squared), the parts to read (`parts`; default all but the
references) or to leave out (`not_parts`), the words allowed between the name and the number
(`window`, 4) and whether "75,3" is a decimal (`decimal_comma`;
without it, "1,234" is read as 1234). A power of ten is part of the
number ("1.2 × 10^-5" is 0.000012). In the text, a value is the
first number after the name in the same clause ("I2 = 75%", "I2 of 80%"), with an interval right after it
("(95% CI 60-85)", "; 95% CI 20-70") as lower and upper; "from 0% to
85%" is a range. Numbered citations ("I2 statistic [27]") and interval
levels ("95% CI") are not values. In tables, a body cell gives a
value when its column heading, row label or own text has the name.
Each row has the value, lower, upper, unit, `relation` (a sign
written before the number: "I2 > 50%" is a cut-off or bound, not an
estimate; words are given as the sign they stand for: "greater than"
>, "at least" >=, "no more than" <=, "approximately" ~; their words
do not count in `window`), the text as written, source (text / table), page, part,
section, the sentence (or the cell as "row label | heading: text")
with the value's offsets, and for tables the table, caption, row,
column, row group and row label. "Between 60% and 85%" is a range. A P
value after the name ("I2 (p = 0.02)") is not its value; for a name such
as "significant", `p_values: true` takes it. Which analysis a value belongs to is not
guessed: use these columns as clues. `run.py --values FILE` does the
same for one paper. The bundled profile has no values; [examples/i2/](../examples/i2/README.md) is a small
profile that has.

### One number per paper: paper_values.csv

A paper gives its I² many times. To compare papers you need one number of
each, and which one is a decision of your study (write it in the
protocol). With `per_paper`, `batch` picks it by your rule:

```yaml
values:
  - name: I2
    phrases: [I2, I², I squared]  # a space is a hyphen or a dash too
    window: 6
    per_paper:
      take: first             # first, median, smallest or largest
      order: [abstract, [results, other, unknown], tables_figures]
      within: [0, 100]        # leave out numbers outside this range
      shares_as_percent: true # 0.45 is 45 in a paper that writes no % sign
```

- `order` names the parts of the paper that count, the first one first.
  Parts in inner brackets are read together, in the order of the paper.
  The order above is the default. Leave the Methods out: their numbers are
  mostly cut-offs.
- `take: first` is the first value in that order. `median`, `smallest` and
  `largest` are over all values that count.
- Cut-offs ("> 50%") and ranges ("0% to 40%") never count.

`paper_values.csv` has one row per paper: the number, `none` if the paper
was read and has no such value, or empty if it could not be read. In
`values.csv`, `used` is 1 for the values it is from, so you can check them.

The answer depends on the rule: the first, the median and the largest I²
of the same papers have different means. The tool also does not know
which analysis was the primary one. To compare the numbers between groups
of papers, see [Means of numbers](rates.md#means-of-numbers---numbers).
