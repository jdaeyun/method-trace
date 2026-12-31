# Building a corpus

The scripts in `corpus/` draw and screen samples of papers. They are not
part of the `methodtrace` command: run them from a copy of the
repository (`python -m pip install -r requirements.txt`). They are how
the samples behind MethodTrace's evaluations were made; see
[docs/architecture/development.md](architecture/development.md) for how
they work. Sample files hold abstracts and screening decisions: keep
them in `corpus_data/`, which is not uploaded to Git. The scripts that
download try again after an error that may pass, such as a lost
connection (`corpus/web.py`).

## Draw a sample from OpenAlex

Draw a random sample of papers that cite Thomas & Harden (2008) from
OpenAlex (needs network access to api.openalex.org; standard library only):

    python corpus/sample_openalex.py --n 20 --seed 1 --pmc-only --out corpus_data/sample1.csv

The same seed gives the same sample while OpenAlex's data stay the same.
The script also writes `sample1.meta.json` with the query, the date and
the counts; keep it. `--pmc-only` keeps papers with a PubMed Central id
(XML can be downloaded; about a quarter of citing papers). `--exclude
earlier.csv` leaves out papers from an earlier sample, so the tuning and
evaluation sets do not overlap. `--filter` adds OpenAlex filters (for
example `publication_year:2010-2025`). Citing a paper is not using its
method: screen the list by hand (columns `include` and `exclude_reason`).
The CSV holds abstracts, so keep it in `corpus_data/`, which is not
uploaded to Git. Optional environment variables: `OPENALEX_API_KEY`,
`OPENALEX_MAILTO`.

## Download the papers

Download the full-text XML of a sample from Europe PMC (open access
subset only; slow, often 10-40 seconds per paper; files already there are
skipped, so you can run it again):

    python corpus/fetch_xml.py corpus_data/sample1.csv corpus_data/xml/

Or get every file of each article (XML, PDF, figures, supplementary
files) from the PMC Article Datasets on AWS (open S3 bucket
`pmc-oa-opendata`, no account needed; the latest version of each
article; IDS.txt has one PMC id per line):

    python corpus/fetch_aws.py IDS.txt corpus_data/aws_media

Read the text of the figures (OCR), table images and supplementary files
of one article folder (for checking; the batch reads supplements with
`--supplements`, see [Supplementary files](batch.md#supplementary-files)). This needs two outside programs, run as separate
processes and not part of MethodTrace: LibreOffice (for .doc, .ppt,
.pps, .xls, .rtf, .odt) and Tesseract (for images). The OCR text is rough: use it to find
where something is reported, not as exact text.

    python corpus/media_text.py corpus_data/aws_media/PMC1234567 corpus_data/aws_media_text/PMC1234567.csv

## Look up the year and journal of PDFs

A PDF does not say in a clear way when and where it was published. Its DOI is mostly found
(column `doi` of `papers.csv`), and this script looks it up in OpenAlex:

    python corpus/add_details.py results/papers.csv --out papers_info.csv

The new file has all columns of `papers.csv`, the empty cells of `title`, `year` and
`journal` filled, and `issn` and `publisher`. Give it to
`map` as `--papers papers_info.csv`, for `--by year` or `--cluster issn`.

- A value from an XML file stays. There `year` is the first publication date; in
  OpenAlex it can differ by a year for a few papers.
- A paper without a DOI, or one that OpenAlex does not have, stays empty; `details` says which.
  `map` puts these papers in the group "(empty)". Fill in the cells by hand if there are only a few.
- The script sends the DOIs to OpenAlex, and nothing else.
- `papers_info.meta.json` has the date and the counts, since OpenAlex changes.

## Screen the sample

For a sample stratified by year, put the frame in a fixed random order
within each year (screen in this order until each year has enough
included papers; the order cannot be overwritten):

    python corpus/order_frame.py corpus_data/frame.csv corpus_data/order.csv --seed 2016 --require aws=yes

Make a workbook to screen the sample against the eligibility criteria in
`corpus/screening.yaml` (with word-search hints such as "says thematic
synthesis in the Methods"; the hints decide nothing). The column
auto_exclude shows papers excluded by the automatic rules in
`screening.yaml` (protocol or scoping review in the title, or "thematic
synthesis" nowhere in a full text that could be read); these rules only
exclude, and their miss rate should be checked on a random sample:

    python corpus/make_screening.py corpus_data/sample1.csv corpus_data/xml/ corpus_data/screening.xlsx

After the title and abstract screening, make the full-text screening
workbook (papers marked yes or unclear) and one readable HTML page per
paper, made from its XML, with "thematic synthesis" marked:

    python corpus/make_fulltext_screening.py corpus_data/screening.xlsx corpus_data/xml/ corpus_data/stage2

Keep the `fulltext` folder next to `fulltext_screening.xlsx`, so the links
in the workbook work. Papers without open access XML get a link to
PubMed Central only.

The workbook also lists the Methods sentences with a material hint
(words such as quantitative, mixed methods, grey literature,
eligibility: hint `material` in `screening.yaml`), which point to where
the included material is described. For a whole frame, a light
full-text check asks two questions only (do the Methods call the
review's own method thematic synthesis; what was synthesised), and
papers marked unclear get the full screening:

    python corpus/make_fulltext_screening.py corpus_data/screening.xlsx corpus_data/xml/ corpus_data/stage2 --light

This writes `light_screening.xlsx` next to the same `fulltext` folder.

## Split into tuning and evaluation sets

After the full-text screening, split the included papers into a tuning
set (the first 20 in the random order) and an evaluation set (the rest),
and make the reference-standard workbook for the tuning set:

    python corpus/make_split.py corpus_data/stage2/fulltext_screening.xlsx corpus_data/split.csv --workbook annotation_data/tuning.xlsx

The split is fixed once written: the script will not overwrite it. A paper
excluded later leaves its set, and no other paper moves in.

Later, make the workbook for the evaluation set from the same split
(papers marked in the column excluded_after_split are left out):

    python corpus/make_split.py --from-split corpus_data/split.csv --set evaluation --workbook annotation_data/evaluation.xlsx

The workbooks have the thematic synthesis items (`items_ts`); give
`--items` with another bundled name or YAML file for another profile.

## Compare PDF and XML reading on new papers

To compare PDF reading with the XML on new papers, draw open access
papers with both files year by year (`corpus/draw_years.py --help`),
read both, and make the report:

    python corpus/draw_years.py corpus_data/sample --years 2016-2025 --seed 1 --quota research-article=100
    methodtrace batch transparency corpus_data/sample/xml --sentences --tables --out XML_RUN
    methodtrace batch transparency corpus_data/sample/pdf --sentences --tables --out PDF_RUN
    python evaluation/pdf_xml_report.py corpus_data/sample/sample.csv XML_RUN PDF_RUN --out REPORT
