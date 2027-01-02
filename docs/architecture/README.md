# Architecture

How MethodTrace is built. The aims, principles and working rules are
in [CLAUDE.md](../../CLAUDE.md); how to use the tool is in the
[README](../../README.md), which names a page of `docs/` for each task.

## From a paper to the map

1. **Read** a PDF ([pdf.md](pdf.md)) or JATS XML ([xml.md](xml.md))
   into sentence records: page, part, section, sentence, is_heading,
   and for table rows table / row / col. Table cells and values:
   [tables-and-values.md](tables-and-values.md).
2. **Match** the profile's items against the sentences
   ([matching.md](matching.md)): one hit row per sentence and item,
   with stage, use, rule and negation. What counts is set by the
   decisions in [scope.md](scope.md).
3. **Judge and count** ([outputs.md](outputs.md)): hits -> found per
   paper and item (judge.py), the paper x item table (batch.py), rates
   corrected for the measured error (make_map.py), the JSON export
   and the viewer.

What goes wrong or is not done yet: [known-limits.md](known-limits.md).
Corpus scripts, packaging, evaluation and tests:
[development.md](development.md).

## Modules

| Module | Does | Docs |
|---|---|---|
| `src/pdf_text.py` | a PDF -> sentences, with its tables as rows and its checks (`extract_sentences`) | [pdf.md](pdf.md) |
| `src/pdf_sections.py` | lines -> sentences with part and section (`SectionReader`) | [pdf.md](pdf.md) |
| `src/pdf_headings.py` | which lines are headings: words, numbers, looks, outline | [pdf.md](pdf.md) |
| `src/pdf_front.py` | title page, abstract and keywords, also without headings | [pdf.md](pdf.md) |
| `src/sentences.py` | words broken at line ends, ligatures, cutting a text into sentences (PDF and XML) | [pdf.md](pdf.md) |
| `src/supplements.py` | supplementary files: read and search them, a flag for a person | [outputs.md](outputs.md) |
| `src/pdf_quality.py` | Notes on the reading of a PDF: garbled text, scanned pages, little text, tables not rebuilt | [outputs.md](outputs.md) |
| `src/pdf_signs.py` | signs without a Unicode value or read as other characters | [pdf.md](pdf.md) |
| `src/pdf_shapes.py` | the same signs by their shape, where the font is not known | [pdf.md](pdf.md) |
| `src/section_names.py` | the common heading names and the part each starts, methods-like headings, letter-spaced headings (shared by the PDF and XML readers) | [pdf.md](pdf.md) |
| `src/pdf_doc.py` | one open PDF (pages, text pages, lines) shared by the PDF readers of a paper | [pdf.md](pdf.md) |
| `src/pdf_layout.py` | the pages without their tables and figures, reading order (`read_layout`) | [pdf.md](pdf.md) |
| `src/pdf_lines.py` | character boxes -> lines with their size, font and place | [pdf.md](pdf.md) |
| `src/pdf_captions.py` | captions of tables and figures | [pdf.md](pdf.md) |
| `src/pdf_tables.py` | where the tables and figures of a page are (`find_floats`) | [pdf.md](pdf.md) |
| `src/pdf_boxes.py` | where tables and figures stand on the page, for `parse` | [pdf.md](pdf.md) |
| `src/pdf_equations.py` | where formulas stand on the page and which sentences belong to them, for `parse` | [pdf.md](pdf.md) |
| `src/letter_marks.py` | raised and lowered letters of PDF and XML sentences, for `parse` | [pdf.md](pdf.md) |
| `src/pdf_tags.py` | tables from the tags of a tagged PDF | [tables-and-values.md](tables-and-values.md) |
| `src/pdf_links.py` | citations from a PDF's internal links (opt-in) | [pdf.md](pdf.md) |
| `src/about.py` | the DOI of a PDF, and papers that are there twice | [outputs.md](outputs.md) |
| `src/xml_text.py` | JATS XML -> sentences (`XmlReader`) | [xml.md](xml.md) |
| `src/table_grid.py` | table cells with their headings and row labels (`build`), doubtful tables | [tables-and-values.md](tables-and-values.md) |
| `src/table_columns.py`, `src/table_rows.py`, `src/table_heads.py` | the columns, the rows and the header of a table, from positions | [tables-and-values.md](tables-and-values.md) |
| `src/values.py` | numbers taken out next to a name | [tables-and-values.md](tables-and-values.md) |
| `src/paper.py` | the sentences of one paper for the matcher | [matching.md](matching.md) |
| `src/profile_options.py` | profile options, defaults and checks | [matching.md](matching.md) |
| `src/matcher.py` | items -> hit rows; stages, uses, negation | [matching.md](matching.md) |
| `src/citations.py` | citations through the reference list | [matching.md](matching.md) |
| `src/phrases.py` | phrases as a simpler way to write patterns | [matching.md](matching.md) |
| `src/shared_patterns.py` | patterns written as lists, and pieces that patterns share | [matching.md](matching.md) |
| `src/explain.py` | why the entries of a profile find, or do not find, a sentence (`phrase --profile`) | [matching.md](matching.md) |
| `src/check_rules.py` | the examples of an items file and of a profile's comments, tried on the rules (`check`) | [matching.md](matching.md) |
| `src/paper_values.py` | one number per paper from its values | [tables-and-values.md](tables-and-values.md) |
| `src/run.py` | one paper -> hits | [outputs.md](outputs.md) |
| `src/batch.py` | many papers -> paper x item table | [outputs.md](outputs.md) |
| `src/parse.py` | the text of papers as JSON or Markdown for other programs | [outputs.md](outputs.md) |
| `src/judge.py` | hits -> found per item | [outputs.md](outputs.md) |
| `src/accuracy.py` | Se / Sp / PPV, Rogan-Gladen rates and intervals | [outputs.md](outputs.md) |
| `src/make_map.py` | rates, co-occurrence, differences by group | [outputs.md](outputs.md) |
| `src/map_numbers.py` | means of numbers and their differences by group (`map --numbers`) | [outputs.md](outputs.md) |
| `src/ppi.py` | prediction-powered rates, DSL input | [outputs.md](outputs.md) |
| `src/sampling.py` | random sample of a batch run to judge by hand | [outputs.md](outputs.md) |
| `src/map_svg.py` | heat maps of co-occurrence | [outputs.md](outputs.md) |
| `src/rates_svg.py` | figures of rates, means and differences with their intervals | [outputs.md](outputs.md) |
| `src/run_record.py` | the record of a run, and the numbers of papers at each step | [outputs.md](outputs.md) |
| `src/export_json.py`, `src/pdf_places.py`, `viewer/` | JSON export, places of the evidence in the PDF, browser viewer | [outputs.md](outputs.md) |
| `annotation/make_workbook.py`, `upgrade_workbook.py`, `annotate.py`, `records.py`, `agree.py`, `compare.py` | the reference standard: a workbook, or a page beside the paper (`viewer/annotate.html`), the agreement between people, and the comparison with the hits | [outputs.md](outputs.md) |
| `src/rulebook.py` | the rule book for people | [outputs.md](outputs.md) |
| `src/__init__.py` | the names for Python programs (`import methodtrace`); each module is loaded when its name is first used | [parsed_papers.md](../parsed_papers.md#from-python) |
| `src/cli.py`, `src/paths.py`, `src/version.py`, `src/errors.py` | the `methodtrace` command, bundled files, version, errors for wrong input | [development.md](development.md) |

## Code structure
- The modules that read PDFs import each other in one direction only, from
  the text of lines up to the whole paper: section_names, sentences;
  pdf_lines, pdf_captions, table_columns, table_rows, table_heads,
  table_grid, pdf_tags, pdf_boxes, pdf_tables, pdf_equations, letter_marks (also for XML), pdf_layout; pdf_headings, pdf_front,
  pdf_sections; pdf_text. (pdf_doc imports pdf_lines inside
  `PdfDoc.lines`.) xml_text uses the modules without pdfium: XML files are
  read without pypdfium2.
- Long reader and matcher functions are split into named steps: xml_text `XmlReader` (one method per
  part of the article; extract_sentences_xml makes one and calls
  read), pdf_sections `SectionReader` (one method per kind of line; it goes
  through the lines of a PDF once), pdf_tables `FloatFinder` (one method
  per way to find a table or figure of a page) and `Sheet` (the grids of
  the page's tables), matcher search
  (stage_rows, dimension_rows, merged_row) and assign_use
  (use_in_sentence, then use_from_context).
- make_map.py is split by kind of work:
  accuracy.py has the statistics of `--accuracy` (Se / Sp / PPV, Rogan-Gladen,
  combined rates, the pair correction and their Monte Carlo
  intervals), map_svg.py draws the heat maps and rates_svg.py the rates, run_record.py
  writes map_run.json and counts the papers for paper_flow.csv, ppi.py has the PPI++ estimator
  (`--reference`), and make_map.py reads
  the tables, groups the papers and writes the files. batch.py takes
  item_accuracy and load_accuracy from accuracy.py.
