# The text of papers for other programs, and their answers

`methodtrace parse` writes the text of papers for other programs.
`methodtrace map` takes the answers of other programs and corrects their
error. Between the two, an LLM or any other classifier can judge items for
which rules work badly, such as the methods of qualitative research.
MethodTrace itself contains no LLM and calls none.

    papers -> methodtrace parse -> your LLM or tool -> llm.csv -> methodtrace map -> rates
                                                                       ^
    a random sample of the papers -> a person judges -> judged.csv ----+

## 1. Write the text

    methodtrace parse paper.pdf --out paper.json
    methodtrace parse papers/ --out parsed/ --parts methods --format md --jobs 4
    methodtrace parse paper.pdf --out - | your-program

`parse` (from version 0.5.0) needs no profile and judges nothing. The papers (PDF
or JATS XML) are read as `methodtrace batch` reads them.
For one paper `--out` is a file ending in `.json` or `.md`; for several, or a
folder, it is a folder with one file per paper and `papers.csv`, or a file ending in `.jsonl`
(JSON Lines: each line is the JSON of one paper, with `NAME_papers.csv` beside it for `NAME.jsonl`). `--out -`
writes one paper to standard output, as JSON or with `--format md` as Markdown; messages go to the error output.

This is what comes out, here for a made-up page with a formula and a table
(shortened; "..." stands for what is left out):

<!-- tests/test_parse.py compares this with what the tool gives -->
```text
"sections": [... {"part": "methods", "heading": "2 Methods", "run_in": false, "sentences": [...
    {"id": "s4", "page": 1, "text": "The fit was good (R2 = 0.82), and the air held little CO2.",
     "marked": "The fit was good (R^2 = 0.82), and the air held little CO_2."}]}, ...],
"tables": [{"id": "t1", "label": "Table 1. Lamps by hall", "page": 1, "bbox": [71.5, 278.0, 372.5, 338.0], ...
    "check": "", "level": "clear", "cells": [...
    {"row": 2, "col": 3, "row_span": 1, "col_span": 1, "role": "body", "header": "Night",
     "row_group": "", "row_label": "North", "text": "42 (16%)"}, ...]}],
"equations": [{"id": "e1", "number": "1", "page": 1, "bbox": [200.0, 140.6, 397.2, 152.2],
               "after": "s3", "cited_by": ["s3"]}]
```

`--parts` keeps only the parts named, with commas between them: `title`,
`abstract`, `keywords`, `introduction`, `methods`, `results`, `discussion`,
`back_matter`, `other`, `unknown`, `tables`, `figures`, `equations`, `references`.
Tables stand apart from the text around them: for the Methods with the
tables of the paper give `methods,tables`. In a PDF, what stands before the
first heading is `unknown`.

**Look at the messages.** A paper without a Methods part is named on the
screen, has `methods_found` = `no` in `papers.csv`, and its file says so. With
`--parts methods` its file has no text. Do not ask for an answer from such a
file: "not reported" would then mean only that no Methods heading was found.
Give the whole paper instead (run it without `--parts`), or leave
the cell of this paper empty (step 3). A file that could not be read has an
error in `papers.csv` and no output.

**Licences.** The files hold the text of the papers. Whether you may share
them, or send them to a service on the internet, depends on the licence of
each paper and on the terms of the service. A model that runs on your own
computer avoids the second question.

### JSON

| Field | Content |
|---|---|
| `format`, `schema_version` | `methodtrace-paper`, 1 |
| `paper_id` | the file name without its ending |
| `file_sha256`, `tool_version` | which file was read, and by which version |
| `input_type` | `pdf` or `xml` |
| `about` | `title`, `doi`, `year`, `journal`; from a PDF only the `doi`, when it is clear ([more](batch.md#title-doi-year-and-papers-that-are-there-twice)); null where not known |
| `methods_found` | whether the paper has a Methods part (with any `--parts`) |
| `parts` | the parts asked for, or `all` |
| `reading` | `status`: `ok`, `note` (see `notes`) or, for XML, `not checked` |
| `pages` | for a PDF `page` (from 1), `width` and `height` in points, of every page; empty for XML |
| `sections` | in the order of the text: `part`, `heading` (empty if there is none), `run_in` (the heading starts the first line of its text, as "Interviews. Two authors ..." or "Theorem 2. Let ...", and stands for a section of a lower level; false for XML, which does not say so), `sentences` |
| `sections[].sentences` | `id` (`s1`, `s2` ... through the whole paper), `page` (null for XML), `text`; and `marked` if the sentence has [raised or lowered letters](#raised-and-lowered-letters) |
| `tables` | `id` (`t1` ...), `label`, `page`, `bbox`, `caption_bbox` ([where it stands](#where-tables-and-figures-stand)), `caption`, `notes`, `check` (a doubt about the table, or `no cells`), `level` ([how plain its layout is](#which-tables-to-look-at): `clear`, `ordinary`, `doubtful`; empty for XML), `cells` |
| `tables[].cells` | `row`, `col` (from 1), `row_span`, `col_span`, `role` (`header` or `body`), `header` (the headings over the cell), `row_group` (the names the row stands under: "Sex" for "Male"), `row_label`, `text` |
| `figures` | `id` (`f1` ...), `label`, `page`, `bbox`, `caption_bbox`, `caption` |
| `equations` | the formulas on lines of their own in a PDF ([where they stand](#where-formulas-stand)): `id` (`e1` ...), `number` ("3" for "(3)", or empty), `page`, `bbox`, `after`, `cited_by`; empty for XML |
| `references` | the entries of the reference list as text |

The ids do not depend on `--parts` or `--format`, but they do on the version
of the tool. Paragraphs are not marked: the readers do not keep where they
end. How well PDFs are read is in [pdf_vs_xml.md](pdf_vs_xml.md).

### Raised and lowered letters

`text` has raised and lowered letters as plain ones: "CO2", "R2", and "coded12" for a raised
citation. A sentence with such letters has a second form, `marked`, as in TeX: `_` before a lowered
letter, `^` before a raised one, and braces around several. Other sentences do not have the field.

    {"id": "s60", "page": 4, "text": "The weight wij fell with CO2 (R2 = 0.4).12",
     "marked": "The weight w_{ij} fell with CO_2 (R^2 = 0.4).^{12}"}

- Give a model `marked` where there is one: it can then tell a citation from a number. To check
  that evidence is in the paper, compare it with `text`.
- In a PDF this is found from the size and the place of the letters, and some are missed or wrong,
  most of all inside formulas. In XML it is what the publisher marked; numbers in `[12]` are
  citations there, raised or not, and are not marked.
- A power of ten has its mark in `text` too ("10^5"). A character `_` or `^` that the paper
  itself prints looks the same as a mark.
- In the cells of tables only a raised number after a number has its mark ("4^1", [tables.md](tables.md)).
- Headings, captions and tables have no such form. The Markdown output has it with `--marked`.

### Where tables and figures stand

For programs that look at the page itself, such as a model that reads
pictures: with `bbox` they need to look only at the tables and figures, or
only at the tables whose `check` names a doubt.

`bbox` is `[left, top, right, bottom]` in points (1/72 inch) from the top left
corner of the page as a viewer shows it, turned and cut as the PDF says.
`caption_bbox` is that of the caption. Both are on `page`.

```python
import json
import pypdfium2                    # comes with MethodTrace; the pictures also need Pillow

paper = json.load(open("paper.json", encoding="utf-8"))
pdf = pypdfium2.PdfDocument("paper.pdf")
zoom = 200 / 72                     # 200 dots per inch
for x in paper["tables"] + paper["figures"]:
    if x["bbox"]:
        left, top, right, bottom = x["bbox"]
        picture = pdf[x["page"] - 1].render(scale=zoom).to_pil()
        # 5 points more on each side
        picture.crop([round(v * zoom) for v in (left - 5, top - 5, right + 5, bottom + 5)]).save(f"{x['id']}.png")
```

- **A table**: around the lines that the tool read as the table, with its notes
  and the rules above and under it. If the tool took too much or too little for
  the table, so does the box.
- **A figure**: around the drawings and pictures next to the caption, with the
  names of axes and panels beside them.
- **null**: XML has no pages. In a PDF the tool found no drawing that surely
  belongs to the caption, for example because the figure is on another page; it
  does not guess. `page` is then the page of the caption. A table without a caption has no
  `caption_bbox`.
- The caption can be inside: where a journal draws a frame around a figure and
  its caption, or sets the caption within the drawing, `bbox` contains
  `caption_bbox`. For the picture alone, cut the caption's box away.
- A box may be a little too large (a drawing in the file can reach further than
  what can be seen of it) or, in a figure of many panels, miss one. Leave a margin,
  and look at some of the pictures before you use them.

### Which tables to look at

`level` sorts the tables of a PDF by how easy their layout is to read
([tables.md](tables.md#table-cells-tablescsv)): `doubtful` (they have a `check`), `ordinary`, or `clear`. So a program
can use the cells of the clear tables and show the others, and the formulas, to a person or to a model that reads pictures:

```python
look_at = [x for x in paper["tables"] if x["level"] in ("doubtful", "ordinary")] + paper["equations"]
```

This lowers the share of wrong tables among those used as they are, but some clear tables are wrong
too, so check a sample of them. Whether the model reads a picture better than the tool reads the page has to be checked as well.

### Where formulas stand

The tool does not read formulas: in the sentences their characters come out in
a wrong order. `equations` says where the formulas on lines of their own stand in a PDF, so
that a person, or a program that reads pictures, can look there, and which
sentences belong to them. (Formulas within a line of text are not listed.)

    {"id": "e2", "number": "2", "page": 4, "bbox": [120.0, 301.5, 540.1, 330.2],
     "after": "s52", "cited_by": ["s52", "s60"]}

- `bbox` has the form of that of the [tables](#where-tables-and-figures-stand): the
  same few lines of code cut out the picture. The number is inside.
- `after` is the sentence that stands before the formula, often the one that says what it
  is for. It can go on with the formula's characters and the "where ..." after them.
  null: not found.
- `cited_by` are the sentences that name the formula by its number, with a word such as
  "Eq.", "Equation" or "Formula" before it ("Eqs. (3)-(5)" names three). A number alone,
  "from (3) we get", is not used, because it may be a citation or an item of a list.
  A number that two formulas have is not linked.

This is found from the layout alone and is not exact. Several formulas under each other without
numbers may share a box, one over many lines may be split, some are missed, and a few entries
are no formulas (a line with a sign such as "=" that stands apart from the text). Look at
the pictures before you use them. For XML the list is empty: XML has no pages.

### Markdown

The same content to read: a heading for each section with its part (`##`, or `###` for a
heading at the start of a line of text, `run_in` in the JSON), each
sentence after its id, and the tables as Markdown tables. The header rows of
a table are one line ("Keepers / Night"), and a row label over several rows is
repeated in each. Pages, boxes, `level` and `equations` are in the JSON only.
With `--marked` the sentences have the [marks for raised and lowered letters](#raised-and-lowered-letters)
("CO_2"); a quote from such a file is not the `text` of the JSON letter for letter.

    ## 2.1 Interviews (methods)

    [s41] Two authors coded the interviews.
    [s42] They met every week.

### From R

The JSON as data frames of sentences and table cells: [r.md](r.md).

### From Python

```python
import methodtrace

paper = methodtrace.parse_paper("paper.pdf")                    # the dict of the JSON above
methods = methodtrace.parse_paper("paper.pdf", parts=["methods"])
text = methodtrace.markdown(paper, marked=True)
```

For this, install MethodTrace into the environment of your program (`pip install`,
not `pipx`). A paper that cannot be read raises `methodtrace.MethodTraceError` or the
error of the PDF or XML reader. The package also has the corrected rates and means of
[statistics.md](statistics.md): `ppi_mean`, `ppi_stratified`, `ppi_difference`, `ppi_cluster`,
`ppi_among`, `ppi_pair`, `ppi_number` and `ppi_number_difference`.
Other names inside the package may change from version to version.

## 2. Let the other tool judge

Ask for each item: 1 or 0, and the ids of the sentences that show it. Then a
few lines of code can find answers whose evidence is not in the paper:

```python
import json

paper = json.load(open("parsed/smith2021.json", encoding="utf-8"))
text = {x["id"]: x["text"] for s in paper["sections"] for x in s["sentences"]}
answer = {"value": 1, "evidence": ["s41"], "quote": "Two authors coded the interviews."}
ok = (all(i in text for i in answer["evidence"])
      and answer["quote"] in " ".join(text[i] for i in answer["evidence"]))
```

This shows that the evidence exists, not that the answer is right: how often
it is wrong is what the judged sample shows.

Write down, for your Methods section: the name and version of the model, the
whole prompt, the settings (temperature, number of runs), the date, and the
version of MethodTrace. An LLM may answer differently on another day, so keep
its answers.

## 3. Bring the answers back

One CSV with a row for every paper: `paper_id`, and a column for each item.

    paper_id,two_coders,reflexivity
    smith2021,1,0.8
    lopez2022,0,0.2
    chen2020,,0

- **1 / 0**: the item is reported or not (1.0 and 0.0 are read as 1 and 0).
- **Empty** (or `NA`, `nan`): no answer. The paper is left out for this item.
  Never write 0 for it. Many empty cells matter: the rate is then that of the
  papers with an answer.
- **Scores from 0 to 1**: a guess of how likely "yes" is, such as the
  probability that a model gives, or the share of "yes" in several runs. It
  must rise with "yes": a model's confidence in its own answer does not (it is
  high for a sure "no" too). It need not be well calibrated. The rates are
  estimated with `--reference`; there is no raw rate for scores, because a mean
  of scores is not a share of papers.

Anything else ("yes", 85) among such values stops with a message. A column
without any number from 0 to 1, like a title or one with "yes" and "no" only,
is not used as an item; its name is printed.

## 4. Judge a random sample, and estimate

    methodtrace map llm.csv --reference judged.csv --out map/

`judged.csv` has the same form, with a person's 1 or 0 (or `unclear`, `n/a`)
for some of the papers. The rates to report are in `rates_ppi.csv`. The
conditions, whatever the tool that gave the answers:

- **The judged papers are drawn at random** from the papers in the table. If
  they were drawn within groups, such as 20 from each year, give the column
  with `--strata`.
- **They were not used to write the prompt.** Papers on which the prompt was
  tried and changed agree with it too well; use other papers for that.
- **The person judges without seeing the tool's answers.** The person's
  values are taken as right.
- **There are enough of them**: 100 or more as a rough guide
  ([statistics.md](statistics.md#how-many-papers-to-judge)).

Nothing has to be assumed about how good the LLM is. A good one gives a
narrower interval than the judged papers alone; a poor one gives about the
same interval or, with few judged papers, a somewhat wider one (column
`gain`: about how many times more judged papers would have been needed
without the tool; below 1 the judged papers alone do better). The correction
is for rates over many papers; the answer for a single paper stays as it was.

**Drawing the sample with MethodTrace.** If the same papers also went through
`methodtrace batch` (any profile), `workbook` draws the sample and makes the
workbook for your own items file. An item that no rule looks for needs no
`match`:

```yaml
version: "1"
items:
  - id: two_coders
    label: Two or more people coded the data
    group: coding
```

    methodtrace batch transparency papers/ --out results/
    methodtrace workbook judged.xlsx --from-batch results/ --sample 100 --items my_items.yaml
    (fill in the workbook)
    methodtrace compare judged.xlsx results/hits/*.csv --papers results/papers.csv \
        --items my_items.yaml --reference-table judged.csv
    methodtrace map llm.csv --reference judged.csv --out map/

`workbook` and `compare` warn that the batch run used another items file: that
is meant here. The columns of `llm.csv` must have the ids of the items as their
names. For regressions (a trend over years, several covariates) add `--dsl`,
and give the covariates with `--papers` (a CSV with one row per paper).
