# Corpus, packaging, evaluation and tests

Scripts around the tool, how it is packaged, and how changes are
checked.

- Corpus scripts: sample_openalex.py, add_details.py (year, journal, ISSN and publisher by DOI, from OpenAlex:
  50 DOIs in one request; one with a comma or a | by itself, since these end a value in a filter), fetch_xml.py (Europe PMC),
  fetch_aws.py (PMC AWS bucket, all files of an article), media_text.py
  (figures by OCR, supplements; for checking only; the readers are those
  of src/supplements.py), order_frame.py
  (fixed random order per year), draw_years.py (a random sample of open
  access papers for each year, with quotas by JATS article type, their XML
  and PDF, weights, sha256 and a log; for pdf_xml_report.py). Usage in docs/corpus.md. fetch_aws.py skips a
  bucket file whose name would land outside the article's folder.
- Packaging (pipx / pip): pyproject.toml maps src/ to the package
  `methodtrace`, config/profiles/ to methodtrace.profiles and
  annotation/ to methodtrace.annotation (the items files as data) and
  viewer/ to methodtrace.viewer (index.html, which `methodtrace export
  --html` fills, annotate.html and annotate.js, which `methodtrace annotate` gives out, and PDF.js in pdfjs/ with its licence). Modules
  import relatively when `__package__` is set, plainly as scripts, so
  both ways keep working (a script puts its own folder on sys.path
  before its first plain import, so `python -I src/run.py` works too);
  `tests/test_cli.py` imports every module as a package, without src/
  on sys.path, and checks that its list names every module. `src/cli.py` is the `methodtrace` command (run, batch, parse, map,
  export, rulebook, phrase, check, profiles, items, annotate, agree, compare; workbook, and upgrade-workbook, agree and compare with a workbook, need openpyxl, extra
  `annotation`). A new module must follow the same import pattern.
- Publishing (`.github/workflows/publish.yml`): a published GitHub
  release builds the sdist and wheel, checks them with `twine check`,
  installs each of them and runs `methodtrace --version` and
  `methodtrace profiles`, then uploads
  them to PyPI by trusted publishing (no token in the repository). The
  tag must be v + the version in `src/version.py`; a development
  version and a GitHub pre-release are refused. Event values reach the
  script through env, not inside its text. A manual run uploads to TestPyPI instead, with
  the development number set to the run number, since a version
  number can be uploaded only once. PyPI and TestPyPI list the
  repository, `publish.yml` and the environment (`pypi`, `testpypi`)
  as the trusted publisher. The README links use full GitHub
  addresses, so they also work on the PyPI page.
- Web site (`website/build.py`, `.github/workflows/pages.yml`): the README and the pages of docs/ (not
  docs/architecture/), the annotation page without a task and the viewer, on GitHub Pages. The
  texts are not copied: the build turns them into HTML by GitHub's rules (markdown-it-py), sets the
  formulas with KaTeX and points links to other files at the files of the release on GitHub. It stops
  at a link or an anchor that leads nowhere, a formula that cannot be read, or a page of docs/ that is
  not in its list `PAGES`; `tests/test_website.py` (a job of its own in GitHub Actions) builds it for every
  pull request. The pages have no script and ask nothing of other sites. A picture is a PNG file in
  docs/ with a text that says what it shows. Each page gives its title, first paragraph and first picture
  as Open Graph tags, which other sites show for a link to it. Published after
  `publish.yml` ended well for a release, from the tag of the latest release; a manual run can
  build another tag or branch. markdown-it-py and KaTeX are not needed by MethodTrace.
- Errors (`src/errors.py`): a library function that meets wrong input
  (a missing file, a profile that does not load, options that cannot go
  together) raises `MethodTraceError`, a ValueError, so code that calls
  it can catch it and go on. `load_profile` checks the whole profile first
  (`profile_options.check_shape`, `check_options`, `patterns`): broken YAML, a
  list where a mapping belongs, a missing key or a pattern that is not
  valid is refused with the file and the place, not while papers are read. Only the main functions, decorated with
  `@reported` (run, batch, parse, map, export, rulebook, check_rules, make_workbook, annotate, agree and the `methodtrace`
  command), turn it, and a FileNotFoundError, into the message and exit status 1, with no
  traceback.
- `src/paths.py`: where the bundled profiles and items files are (the
  installed package first, then the repository: installed, the folder
  above is site-packages); `resolve_items` finds an items file by path
  or bundled name. Standard library only, so any module can import it.
  pyproject.toml packages every `annotation/items*.yaml`.
- `config/profiles/`: the bundled profile, transparency.yaml (draft; items in
  annotation/items_transparency.yaml); changes in CHANGELOG.md. The items file that a profile names is
  looked for beside the profile first, then among the bundled ones (`run.choose_items`).
- `tests/profiles/`: three profiles with their items files that only the tests use, because they have
  options the bundled one does not ([README](../../tests/profiles/README.md)). Not in the package.
- `evaluation/` (not packaged): run_sets.py (batch + compare.py on the
  sets of a YAML file; a set may name a `supplements` folder: batch
  --supplements and compare --supplement-hits, so the supplement hits
  of items with `supplements: true` (a PRISMA / ENTREQ checklist given
  as a file) are scored as the items file says; summary.csv
  (with a supplements column), run_info.json; a used run folder is
  replaced only with --overwrite and only if it has run_info.json),
  diff_runs.py (changed cells with FP / FN before and after; --rows),
  pdf_vs_xml.py, tables_vs_xml.py (PDF table cells against the XML
  cells of the same papers, from two tables.csv). structure_vs_xml.py
  (PDF reading against XML reading without a profile: running text
  found and added, parts, sentence ends and headings per paper (the
  XML's caption labels and structured-abstract labels are not counted
  as headings: NOT_HEADINGS), from
  two batch runs with --sentences --all-parts; parts are compared
  through runs of 5 words without order, since tables and figures sit
  in other places; summary by a column such as the publisher, or by
  the program that made each PDF with --pdf-group PDF_FOLDER
  creator|producer (not both; a PDF pdfium cannot open is grouped as
  "(unreadable)"); the summary also gives Methods, Results and back-matter
  recall and precision pooled over words). pdf_xml_report.py (the
  measures of both scripts and the items for a sample, by year,
  publisher, article type, tagged PDF and journals the rules were written
  with, weighted, with 95% intervals by papers and by journals; a PDF
  that cannot be read counts as nothing found; formulas in its
  docstring). speed.py (seconds per paper and page on one core, with the
  computer and the versions). ppi_coverage.py (on a sample where every paper has a reference value, plays out many
  studies that judge n random papers and reports the coverage and width
  of the PPI++ interval and of the judged sample's own interval, the
  bias and the width ratio, per item and n; from a batch table and a
  reference CSV; --corpus N plays out a large corpus instead of the
  sample itself; results in docs/ppi_coverage.md). The agreement of the
  PDF and XML readers on 2600 papers drawn after release 0.3.0
  (draw_years, pdf_xml_report, speed) is in docs/pdf_vs_xml.md, with the
  list of papers and all measures in docs/pdf_vs_xml/. These papers are
  for measuring: do not write or change a rule on them, and leave their
  ids out of later draws (`draw_years.py --exclude`). other_tools.py
  (writes the output of GROBID, Docling, PyMuPDF4LLM or pypdfium2 in the form of a
  batch run and measures all against the XML; docs/pdf_tools.md).
  `evaluation/arxiv/` has the comparison on arXiv papers (docs/pdf_tools_arxiv.md; steps in its README.md):
  groundtex.py (whole papers: sample, fetch, the truth in the form of a
  batch run, other_tools.py with a few rules of its own), single_tables.py
  (single tables on pages of their own, with and without a caption), latex_cells.py (the cells of a
  LaTeX tabular) and run_tool.py (the other tools with the settings used).
  Its papers marked "final" in docs/pdf_tools_arxiv/papers.csv are for measuring, as the 2600 are. The sets file with real paths stays outside the
  repository. This is how rule changes are checked: one change at a
  time, on the annotated and the unannotated sets (CLAUDE.md, Tests).
- `examples/`: four made-up papers for the default profile (XML, written for the example), and
  `make_papers.py` and `fill_workbook.py` of the worked example
  (`docs/worked_example.md`), which make 600 more and fill a workbook with the truth
  about them. `tests/test_worked_example.py` runs both and compares every number of
  the page and the README with the run. A rule change that alters them needs the page, its
  figure (`map/rates_ppi_by_year.svg`, as PNG) and the README updated.
- `examples/i2/`: a small profile with its items file and five made-up papers, to show how a profile is written.
  `tests/test_i2_example.py` compares the tables of its README with a run.
- `tests/ts_example/`: four made-up papers for the thematic synthesis profile, with reference
  values. `tests/test_examples.py` runs all steps on them. These and the papers in
  `examples/` are the only XML files not ignored by .gitignore.
- `tests/`: one `test_*.py` per area, run all with
  `python tests/run_all.py`: the matcher (`test_matcher.py`, about 300
  made-up sentences in `cases.yaml`), phrases, profile options, the
  readers (XML, PDF, PDF links and quality, tables, values), citations,
  supplements, the bundled profile and those of `tests/profiles/`, batch, map, export, the command line,
  the rule books, annotation, the sample to judge, corpus and evaluation
  scripts, examples
  and consistency. The test PDF is made at run time by
  `tests/make_pdf.py`, so no PDF is stored in the repository.

- `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md` and `CONTRIBUTING.md`: for people who report or change something.
  `tests/test_versions.py` checks the forms, and the names that `docs/versions.md` promises to keep against a run on the examples.

## Run from the repository

    python -m pip install -r requirements.txt

Tested with Python 3.9.25, 3.10.20, 3.11.18, 3.12.3 and 3.13.18 on Linux
(all tests pass), with the lowest versions in `requirements.txt` (PyYAML
6.0.1, openpyxl 3.1.0, pypdfium2 5.0.0, pypdf 5.0.0) and with current ones. pypdfium2
4.x is not supported (it marks hyphens at line ends differently). To
repeat our development runs exactly, install the versions in
`requirements-lock.txt` instead. It has the versions behind the numbers in [pdf_vs_xml.md](../pdf_vs_xml.md) and
[pdf_tools.md](../pdf_tools.md), and changes with them. pypdf is held below 8, as an error inside it only leaves signs out (`PdfDoc._font_tables`):
allow a new major version after the tests pass with it and the development PDFs give the same signs.

Run the tests:

    python tests/run_all.py

`run_all.py` runs every `tests/test_*.py` file (each can also be run on
its own). `test_consistency.py` checks that every `match` in
each `annotation/items*.yaml` names an item or use that is in its profile.
GitHub Actions runs the same tests on every pull request (Python
3.9-3.13, the exact and the lowest dependency versions, and the
installed command on Linux and Windows; macOS on main).
`tests/installed_command.sh` runs the installed command outside the repository, one command after the other, so that a file missing from the
package is seen. publish.yml runs it on the wheel and the source archive before they go to PyPI.

`test_r_page.py` runs the R code of [docs/r.md](../r.md) on made-up papers. It needs R with the package
jsonlite and is skipped without them; GitHub Actions has a job with both (`REQUIRE_R=1`).

The viewer has a test of its own, in a real browser and opened from a
file, on made-up papers (`tests/viewer_files.py`). It needs Node and
Playwright, so `run_all.py` leaves it out; GitHub Actions runs it in
Chromium, Firefox and WebKit (Safari's engine, as Playwright builds it for
Linux), and all three must pass:

    npm install --no-save playwright
    npx playwright install chromium firefox webkit
    BROWSER=firefox node tests/viewer_browser.js
    BROWSER=firefox node tests/annotate_browser.js

The second is for the page of `methodtrace annotate`, with its server.

A check says what the viewer promises, not how one browser does it.

Search a text file with one sentence per line:

    python src/matcher.py config/profiles/transparency.yaml sentences.txt hits.csv

The test sentences were written by us. The test PDF and the test XML are
made-up papers, made when the tests run. Please do not add papers, or text
copied from papers, to this repository.

## Check a rule change on your check sets

`evaluation/` repeats the checks used to develop the rules: run the tool
on every check set, compare the annotated sets with their workbooks, and
list what changed between two runs. Copy `evaluation/sets.example.yaml`
next to your papers and workbooks (outside the repository) and fill in
the paths; then:

    python evaluation/run_sets.py my_sets.yaml --out runs/before
    (change a rule)
    python evaluation/run_sets.py my_sets.yaml --out runs/after
    python evaluation/diff_runs.py runs/before runs/after --rows
    python evaluation/pdf_vs_xml.py runs/after my_sets.yaml

A set may name a `supplements` folder (one folder per paper id, as for
`batch --supplements`): the batch then reads the supplements, and
compare.py counts the supplement hits of items with `supplements:
true` (a PRISMA or ENTREQ checklist or a PRISMA flow diagram given as
a file), as the reference standard does.
`run_sets.py` writes, for each set, the batch output and (for annotated
sets) compare.py's results and disagreements, plus `summary.csv` and
`run_info.json` (versions, git commit, the sets file and its SHA-256).
`diff_runs.py` lists every paper x item cell that changed, with the
disagreement with the reference standard before and after (FP, FN, "-"
for agreement), and with `--rows` the hit rows whose use, use basis or
negation changed. Keep a change only if it removes errors on the
annotated sets and the changes on unannotated sets read as correct.

## Changing a test

A test is a goal, written before or beside the code. It is not moved to
where the code happens to land.

- **A failing test: fix the code.** Also when the test is new and its
  rule was written a minute ago. If the code cannot do it yet, keep the
  rule out, or write the case down in `known-limits.md` and in the pull
  request; do not make the input easier until it passes.
- **An expected value comes from the definition**, not from the output:
  counted by hand, a formula, the items file. It is never copied from
  what the tool printed.
- **A test changes for two reasons only**: the tool is meant to behave
  differently (say so in CHANGELOG.md), or the test was wrong (say how
  the right value was found without the tool). Loosening a condition,
  taking a case out, and changing an input count as changes.
- **A check accepts one result** (no "A or B") and can fail; nothing
  stands after a test file's exit. `tests/test_tests.py` checks this,
  in the browser tests (`.js`) too.
- **A measure is a goal too**: when a script in `evaluation/` or
  `annotation/compare.py` counts in another
  way, the numbers before and after are both measured in the new way,
  and the report says how much of the change comes from the measure.
- Every changed test goes in `tests/CHANGED_TESTS.md`, under
  "Unreleased", with its reason.
  `tests/compare_tests.py BASE` lists them, also a check whose text is
  the same but whose input now comes from another statement (in the Python tests only: in
  the browser tests and in `evaluation/` it compares statements, and does not follow where a value comes from); the job
  `changed-tests` fails a pull request that lacks one, and shows the old
  and the new text in the summary of its run. It cannot tell a good reason from a
  bad one: that is for the person who merges, so the description of the
  pull request names the changed tests too.
