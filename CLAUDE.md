# MethodTrace: notes for Claude

Write all project files in plain English.

## What MethodTrace is
A rule-based tool for meta-research on how papers report their methods.
The default profile is `transparency` (transparency indicators in any
field: competing interests, funding, registration, data and code
shared, reporting guideline). It is the only one in the package. Three
more, never evaluated, are in `tests/profiles/` for the tests.
Each profile names its own items file. For each paper and item, the
tool says whether the item is reported and shows where (the evidence
sentences with context). Each item needs a measured error rate (recall
and precision against a reference standard made by hand), so that
totals over many papers can be corrected and the error reported.
Perfect accuracy for single papers is not needed. The tool writes a
paper x item table that others can analyse in their own way.

## Principles
- The tool draws a rough map; close reading stays with people. Each result
  comes with its evidence sentences as a starting point for that reading.
  Switch an item to automatic judgement only when its recall and precision
  reach the target; for other items, show the evidence sentences and let a
  person decide.
- Always output the evidence sentences (with context) next to each result,
  so a person can check it later.
- Deterministic. Do not use an LLM in the core. If the tool cannot decide,
  output `unassigned`.
- Keep method-specific words out of the code. Put them in YAML dictionaries.
  The design should work for other methods, not only qualitative research.
- Validate each profile on new papers before claiming its accuracy.
  Until validation is done, say clearly that performance has not been
  measured.
- Keep the MIT license. Do not add AGPL or GPL parts (for example PyMuPDF,
  Poppler, or code from rtransparency).
- Do not commit paper PDFs, text copied from papers, or extraction results.
  Write our own test sentences.

## Decision: Python is the main version
- Why: we must repeat validation many times (batch runs, scoring, dictionary
  fixes); it must handle thousands of papers; results must be reproducible;
  and Python has better PDF text extraction.
- PDF extraction: pypdfium2 (Apache/BSD), and pypdf (BSD) for the glyph
  names of signs pdfium cannot read. GROBID (section detection)
  and spaCy (parsing for tool uses) were tried and made
  the results worse on the check sets than our own rules: neither is
  used.
- Distribution: installable with pipx (`pipx install .`), one command
  `methodtrace`. Do not require Docker.
- Matching runs in Python only:
  the browser viewer reads the exported JSON and does not match, so
  dictionary regexes need not work in JavaScript any more. Patterns
  ignore case by default; set `case_sensitive: true` on an item when
  case matters.

## Where things are documented
CLAUDE.md holds the aims, principles and working rules. How the code
works is in `docs/architecture/` (start at its README.md: the pipeline
and a table of every module):
- `scope.md`: decisions on what the bundled profile counts (for the three
  of the tests: `tests/profiles/README.md`).
- `pdf.md`, `xml.md`: the two readers.
- `tables-and-values.md`: table cells, matching in tables, values.
- `matching.md`: Paper, profile options, matcher, citations, phrases,
  negation and brackets.
- `outputs.md`: run, batch, judge, make_map (with accuracy, PPI++
  and map_svg), export, viewer, rule book.
- `development.md`: corpus scripts, packaging, evaluation, examples,
  tests.
- `known-limits.md`: known errors and what is not done yet.

The README is short: what the tool does, a quick start and a table that
names a page of `docs/` for each task. How to use it is on those pages:
`batch.md` (run, batch, output files, supplements, viewer), `tables.md`
(tables.csv, values.csv), `rates.md` (map, workbook, compare),
`profiles.md`, `rules_with_ai.md`, `pdf_reading.md`, `parsed_papers.md`, `corpus.md`,
`evaluation.md`. Add new options there, not in the README.

`docs/statistics.md` gives the formulas of the rates, corrections,
intervals and assumption checks (accuracy.py, ppi.py, make_map.py,
compare.py); update it when one of them changes.

When code changes, update the matching file in `docs/architecture/`
(not CLAUDE.md), and CHANGELOG.md. The docs describe the behaviour as
it is, without saying who decided it or asked for it ("decision by
the user", "asked by the user"): that history goes in CHANGELOG.md
only, as does the month of a change. A new module goes in the module table of
`docs/architecture/README.md`.

## Versions
- The code version is in `src/version.py` (one place). Each profile
  and its items file (`annotation/items*.yaml`) carry their own
  `version`. `papers.csv`, `paper_items.csv`, `hits/` and `values.csv` have `tool_version` and `profile_version` in every row.
- List changes in CHANGELOG.md.
- `docs/versions.md` says what each number of a version may change, and which
  names of commands, files and columns stay until the next middle number.
- Between releases: the code and
  any YAML file whose rules changed carry a development version of the
  next release (e.g. "0.3.0.dev0"), so output made from main is not taken
  for the last release; CITATION.cff keeps the last release
  (tests/test_consistency.py allows this). A file that changed only in
  comments keeps its version.
- A release: set the new version in `src/version.py` and in
  `CITATION.cff` (`version`, `date-released`; tests/test_consistency.py
  checks they match), move "Unreleased" in CHANGELOG.md and in tests/CHANGED_TESTS.md to the version,
  merge, then make a GitHub release with tag vX.Y.Z. Zenodo archives
  each release and gives it a DOI (the concept DOI covers all
  versions); add the DOI to CITATION.cff and the README once known.
  The release also starts .github/workflows/publish.yml, which builds
  the package and puts it on PyPI (`methodtrace`) by trusted
  publishing; it stops if the tag is not v + the version. A version
  on PyPI cannot be replaced, so try a manual run of the workflow
  (TestPyPI) first when the packaging has changed: it needs a
  development version, so run it before setting the release version.
  Right after the release, set `src/version.py` to the development
  version of the next one.

## Tests
- Run all with `python tests/run_all.py` (Python 3.9-3.13). GitHub
  Actions (.github/workflows/tests.yml) runs them on every push to main
  and every pull request: Python 3.9-3.13, the lock versions, the lowest
  versions of requirements.txt, and the installed command on Linux,
  macOS and Windows (macOS only on main and on a manual run: its
  runners are often too busy for pull requests), and the viewer in Chromium,
  Firefox and WebKit (`tests/viewer_browser.js`; extend it when the viewer changes). Keep requirements.txt lower bounds and the
  "lowest versions" job in step. Test
  sentences are made up; the test PDF and XML are made at run time.
- A failing test means: fix the code. Never change an expected value, an
  input, a condition or a measure so that it passes, and never copy an
  expected value from the output. If the code cannot do it, say so (known
  limit). A test changes only when the behaviour is meant to change or
  the test was wrong; list it with the reason in tests/CHANGED_TESTS.md
  and in the pull request (docs/architecture/development.md, "Changing a
  test"). Run `python tests/compare_tests.py origin/main` before a commit.
- A change to the rules is checked on the annotated papers and on
  unannotated papers (new false hits, lost hits) before it is kept,
  with evaluation/run_sets.py and diff_runs.py;
  changes are proposed and tested one at a time.
