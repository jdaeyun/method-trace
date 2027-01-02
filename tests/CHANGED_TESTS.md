# Changed tests

A test says what the tool should do. When one fails, the code is fixed,
not the test. This list has every test, test case and measure
(`evaluation/`, `annotation/compare.py`) that was changed or taken out
after it was written, with the reason. `python tests/compare_tests.py
origin/main` finds them and prints the lines to add under "Unreleased"; a pull request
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

- `annotate_browser.js: answers to a definition that has changed are marked`: wrong test: it took a version to be digits and points only, but the items file has
  a development version when its text changes between releases (CLAUDE.md, "Versions"). The right value is the `version` that stands in
  `annotation/items_transparency.yaml`; the check now asks for exactly this one.
- `test_examples.py: check`: same meaning: the four papers for thematic synthesis, their reference values and `fill_workbook.py` were moved from `examples/` to
  `tests/ts_example/`; every step and every expected value is as before. The new examples have `test_worked_example.py`.
- `test_export.py: batch on the examples`: same meaning: the same papers and the same profile, both at their new place.
- `test_transparency_profile.py: how the cases are judged`: same meaning: the sentences of two new lists (words that are, or are not, a place for the
  data) are counted in the total too. The cases are judged as before. Since January 2027 the quoted examples in the comments of the profile are tried as well, each one a case more; the cases from before are unchanged. They are read by `src/check_rules.py` now, in the same way as before by the test itself.
- `compare.py: main`: same meaning: only the example in the help text of `--items` is another, and the hits/ folder can stand for the files in it
  (the same files are read).
- `test_check_rules.py: f'comment {comment!r}'`: same meaning: three more comments, the others as before.
- `test_r_page.py: run_page`: same meaning: the code that looks at what the page leaves behind also tries `as_grid` on one more table; what it kept before is as it was.
- `test_versions.py: the page names the columns of five files`: behaviour: docs/versions.md promises the columns of `rates_ppi.csv` and
  `differences_ppi.csv` too; they are compared with what `map` writes, as the others are.
- `test_versions.py: f'{command[0]} runs'`: same meaning: one more command, a `map` with judged papers.
- `test_versions.py: f'{name} has the columns that the page promises'`: same meaning: the two new files come from that command; the others as before.
- `test_worked_example.py: commands`: behaviour: the page starts `fill_workbook.py` with `pipx run`, as a Python beside pipx has no openpyxl (docs/worked_example.md).
  The test runs the script with its own Python.
- `run_sets.py: items_of`: behaviour: the items file a profile names is looked for beside the profile first (docs/profiles.md).
- `test_annotate.py: tool items ask for the tool and the basis`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotate.py: another items file is refused`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotation.py: item ids are unique`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotation.py: TTE workbook: scope names the protocol table`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotation.py: upgrade copies filled rows`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotation.py: renamed item: not dropped, not new`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotation.py: renamed from two old ids: the filled one moves`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotation.py: items file without a version: a workbook can be made and upgraded`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotation.py: retired item in the old workbook kept, other retired items not`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_annotation.py: workbook: unknown items name lists the bundled ones`: behaviour: `items_transparency` is the only bundled items file now (CHANGELOG.md).
- `test_batch.py: check`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_batch.py: batch summary: the Methods-only warning only for a Methods-only profile`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_cerqual_profile.py: how the cases are judged`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_citations.py: check`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_cli.py: all modules import as a package`: behaviour: the new modules `shared_patterns` and `check_rules` are in the list of modules.
- `test_cli.py: bundled profiles listed`: behaviour: the list is exactly `transparency` (CHANGELOG.md); stricter.
- `test_cli.py: bundled profile found by name in package mode`: behaviour: asked with `transparency`, the only bundled profile (CHANGELOG.md).
- `test_cli.py: f'no Methods part, profile {_name}'`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_consistency.py: config/profiles/thematic_synthesis.yaml`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_consistency.py: config/profiles/target_trial_emulation.yaml`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_consistency.py: config/profiles/cerqual.yaml`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_corpus.py: hint: not in title/abstract`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: part`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: hint: one Methods sentence`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: hint: references not counted`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: hint: first sentence shown`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: hint without full text`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: full text page with marks`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: pmcid`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: methods text with heading`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: sentences naming the method, with their part`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: Methods sentences with a material hint`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: link to the page, or a note when there is no XML`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: PMC link for every paper`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: columns for the full-text decisions`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: material hint column after ts_sentences`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: light check: two questions only`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: light check: computed main_analysis`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: light check: dropdowns only for its own columns`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: light check: its own guide`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: full workbook kept`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: f'material hint: {text}'`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: reason list fits in a dropdown`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: too long a dropdown list stops`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: a long list goes to a hidden Lists sheet`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: a second long list gets the next column`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: inclusion basis values`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: new reasons in the criteria`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: split: first ranks are tuning`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: from_split: one set, without papers excluded later`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: split saved by Excel (BOM) read`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: _ids`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: split workbook: thematic synthesis items by default, --items for another`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: auto: protocol title`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: auto: protocol adherence is not a protocol`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: auto: scoping review title`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: auto: no thematic synthesis anywhere`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: auto: named only in the abstract keeps the paper`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: auto: unread full text is not excluded`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: auto: short text is not excluded`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: auto: a reference title does not count`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: empty screening workbook`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: empty full-text screening workbook`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: full-text screening: a broken XML file is a paper without full text`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: full-text screening: ids in capitals, as the files are named`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: screening: full text by the PMC id only`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: full-text screening: an id that would leave the folder is refused`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_corpus.py: refused`: behaviour: the script was taken out with the profile it was for (CHANGELOG.md).
- `test_evaluation.py: sets file read relative to its folder`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_evaluation.py: profile: transparency when the sets file names none`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_evaluation.py: profile: a bundled name or a file next to the sets file`: behaviour: asked with `transparency`, the only bundled profile (CHANGELOG.md).
- `test_evaluation.py: sets file: supplements folder read relative to its folder`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_examples.py: batch on the examples`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_examples.py: workbook made`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_examples.py: map ran`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_examples.py: export wrote the viewer page`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_export.py: export without --out or --html refused`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_export.py: export of a folder without papers.csv refused`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_export.py: export writes JSON and HTML (making a new folder)`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_export.py: papers.csv records the items file by its bundled name`: behaviour: asked with the bundled profile on the examples. That a file which is not bundled is recorded by its path is a check of its own.
- `test_export.py: export with another items file than the recorded one warns`: behaviour: the recorded file is not bundled any more, so the warning names its path.
- `test_export.py: items_label: a bundled file by name, another file by its path`: behaviour: asked with `items_transparency`, the only bundled items file (CHANGELOG.md).
- `test_export.py: values.csv rows go to their paper`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_map.py: items file: check_analysis_checked and q_reflexivity are person_decides`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_map.py: a wrong --items name: a clear error`: behaviour: `items_transparency` is the only bundled items file now (CHANGELOG.md).
- `test_matcher.py: how the cases are judged`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_numbers.py: no paper_values.csv without per_paper`: same meaning: the same profile or items file, now in `tests/profiles/`. Its items file is copied beside the changed profile.
- `test_pdf.py: running header removed`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_pdf.py: numbered list in Methods stays Methods`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_pdf.py: f'contributions section: {title}'`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_pdf.py: table caption and rows leave the Methods`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_pdf_links.py: coreq_rows`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_pdf_quality.py: check`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_phrases.py: check`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_phrases.py: f'phrase --profile {name}: the hits and negations of the search'`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_places.py: evidence of a supplement has no place in the paper`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_places.py: export: a PDF that batch could not read does not stop the others`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_profile_options.py: the bundled profile passes`: same meaning: renamed `the thematic synthesis profile passes`; the same profile, now in `tests/profiles/`.
- `test_profile_options.py: load_profile refuses it with the file and the key named`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_rulebook.py: check`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_rulebook.py: docs/rulebook_ts.md is up to date (python src/rulebook.py thematic_synthesis --out docs/rulebook_ts.md)`: behaviour: the profile is not part of the package any more, and its rule book in docs/ was taken out (CHANGELOG.md).
- `test_rulebook.py: TTE: every active item finds its rules`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_rulebook.py: docs/rulebook_tte.md is up to date`: behaviour: the profile is not part of the package any more, and its rule book in docs/ was taken out (CHANGELOG.md).
- `test_rulebook.py: cerqual: every active item finds its rules`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_rulebook.py: docs/rulebook_cerqual.md is up to date`: behaviour: the profile is not part of the package any more, and its rule book in docs/ was taken out (CHANGELOG.md).
- `test_rulebook.py: methodtrace rulebook writes the same rule book`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_rulebook.py: TTE rule book without --items uses items_tte.yaml`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_rulebook.py: TTE profile with the thematic synthesis items is refused`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_supplements.py: check`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_supplements.py: export judges as the batch: PRISMA found from the supplement`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tables.py: batch --tables writes one row per cell`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tables.py: without --tables no tables.csv`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tables.py: run with table_text cells matches in the cell unit`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tables.py: a profile with another table_text is refused`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tables.py: hits name the unlabelled table; the section stays the section`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tables.py: tables.csv has the group of a row`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tte_pipeline.py: check`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tte_pipeline.py: batch: the TTE items, without --items`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_tte_pipeline.py: f'batch: the thematic synthesis items are refused ({given!s:.30})'`: same meaning: renamed; the items of thematic synthesis by path, and the bundled ones by name.
- `test_tte_pipeline.py: batch: --items by bundled name`: behaviour: asked with `transparency` and its items, the only bundled ones (CHANGELOG.md).
- `test_tte_pipeline.py: batch: an unknown items name is refused with the bundled names`: behaviour: `items_transparency` is the only bundled items file now (CHANGELOG.md).
- `test_tte_pipeline.py: resolve_items: a bundled name with or without .yaml`: behaviour: asked with `items_transparency`, the only bundled items file (CHANGELOG.md).
- `test_tte_profile.py: how the cases are judged`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_values.py: run on XML with phrases: the Results sentence (with its interval after ';') and the table cell, not the Methods`: same meaning: the same profile or items file, now in `tests/profiles/`. Its items file is copied beside the changed profile.
- `test_values.py: no values.csv without values in the profile`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_values.py: the rule book lists the values`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_values.py: a value entry without a pattern is refused`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_xml.py: tool hits from methods only`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_xml.py: XML: citation by number found in Methods`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_xml.py: superscript after a space found as [3]`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_xml.py: Thomas & Harden found inside a range [1–5]`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_xml.py: author-year citation found by xref id`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_xml.py: year-only xref: the citing sentences, not the search date`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_xml.py: contributions: checking hit kept, tool hit and acknowledgements left out`: same meaning: the same profile or items file, now in `tests/profiles/`.
- `test_xml.py: f'contributions read: {name}'`: same meaning: the same profile or items file, now in `tests/profiles/`.

## 0.10.0

- `test_map.py: ppi_cluster: lam and variance by the paper's equations`: behaviour: for the weight, the error of a judged paper is taken from the
  rate of the judged papers, 0.5 here, not from the rate at lam = 1, 0.55 (docs/statistics.md, Cluster-Robust PPI++, "Rate for the weight"). The
  equations are the same.
- `test_map.py: ppi_cluster: a rate above 1 is set to 1, raw_rate keeps it`: behaviour: with that weight the old sample gives 0.995, which is not
  past 1. The new one does by the sums written out above it (1.006).
- `test_numbers.py: command`: behaviour: in "judged papers drawn by a column of --by", the paper that the tool could not read is not counted any more: 23 of
  29 early papers are 79%, where 24 of 30 were 80% (docs/rates.md, CHANGELOG.md).
- `compare.py: read_records`: same meaning: `settled_by` is read without regard to capitals and spaces, as `reported` is. No number of a file that `agree` wrote changes.
- `compare.py: main`: behaviour: it stops for more of the files it writes when answers are not settled (docs/rates.md, CHANGELOG.md). What it counts is the same.
- `compare_tests.py: template_end`: wrong test: it stopped with an error, or at the wrong place, at a comment or a regular expression in a `${...}`, and "++" was two signs.
- `compare_tests.py: js_tokens`: wrong test: the same; its loop is in `js_piece` now.
- `compare_tests.py: []`: wrong test: see the next line.
- `compare_tests.py: changed`: wrong test: a new check with the same step before an old one was listed as "at another place". The steps are
  paired by the longest row of steps that both versions have in the same order; a step that changes places is still listed.
- `test_consistency.py: headings`: same meaning: the check of CITATION.cff accepts one result for a release and one for a development version, no longer either of them.
- `test_tests.py: either`: wrong test: "not (A and B)" accepts one thing or another, and "not (A or B)" does not (De Morgan).
- `test_tests.py: both`: wrong test: the same.
- `test_tests.py: weak`: wrong test: the results that test_consistency.py adds to `checks` were not looked at.
- `test_tests.py: weak_js`: wrong test: "||" within brackets or a "!" was not seen.
- `test_tests.py: f'{path.name}: every check can fail and accepts one result'`: same meaning: the text of the file is read once, for the new check of its end too.
- `test_table_errors.py: f'{name} fails: the cells are kept, and the table says so'`: same meaning: also for the new step `under_last_names`; the two others as before.
- `test_map.py: ppi_cluster_difference: other journals: the variances add`: wrong test: for two groups of 10 other journals
  each it expected 20 / 19, the G / (G - 1) of all 20. The variance of each group has 10 / 9, and for groups without a common
  journal the variance of the difference is the sum of the two (docs/statistics.md, Cluster-Robust PPI++, Differences).
- `test_values.py: f'power of ten: {_text}'`: behaviour: in the case "9 × 10^400": a power too large for a number gives no row; before, it gave a row
  without a number (CHANGELOG.md).
- `annotate_browser.js: the page lists the papers and the items`: same meaning: `savedBy` takes the words "Saved in" away after each wait and waits until nothing is on its way, so that a wait cannot end with the words of the save before it.
- `annotate_browser.js: number: one is taken over with its number`: same meaning: `savedBy` takes the words "Saved in" away after each wait and waits until nothing is on its way, so that a wait cannot end with the words of the save before it.
- `annotate_browser.js: settle: only papers and items with something to settle are shown`: same meaning: `savedBy` takes the words "Saved in" away after each wait and waits until nothing is on its way, so that a wait cannot end with the words of the save before it. The first two papers have changed places (see "settle: all done").
- `annotate_browser.js: number: the server saves it too`: same meaning: `savedBy` takes the words "Saved in" away after each wait and waits until nothing is on its way, so that a wait cannot end with the words of the save before it. The loop that read the file again and again is not needed any more.
- `annotate_browser.js: settle: all done, it opens at the first paper that had something`: wrong test: the test itself had gone to that paper before it looked; it now looks right after the page is loaded anew. And the paper was the first of all, so a page that always opens at the first would have passed: one without anything to settle now stands before it.
- `annotate_browser.js: settle: keys change nothing in a paper that is settled`: same meaning: the first two papers have changed places (see the line above).
- `cases.yaml: Coding was done on paper rather than in NVivo.`: same meaning: stricter: names the items that are negated; until now the case did not look at the negation. By the words: what stands after "not", "no" or "rather than" in its clause is negated.
- `cases.yaml: No studies were excluded on the basis of quality.`: same meaning: stricter: names the items that are negated; until now the case did not look at the negation. By the words: what stands after "not", "no" or "rather than" in its clause is negated; that nothing was excluded is itself stated.
- `cases.yaml: We chose thematic synthesis rather than meta-ethnography or critical interpretive synthesis.`: same meaning: stricter: names the items that are negated; until now the case did not look at the negation. By the words: what stands after "not", "no" or "rather than" in its clause is negated, both of them.
- `cases.yaml: Studies were not excluded or weighted on the basis of the quality of reporting assessment.`: same meaning: stricter: names the items that are negated; until now the case did not look at the negation. By the words: what stands after "not", "no" or "rather than" in its clause is negated; that nothing was excluded is itself stated.
- `cases.yaml: No studies were excluded as a result of the quality assessment.`: same meaning: stricter: names the items that are negated; until now the case did not look at the negation. By the words: what stands after "not", "no" or "rather than" in its clause is negated; that nothing was excluded is itself stated.
- `cases.yaml: No papers were excluded based on quality, but lower quality studies were given less weight in the discussion.`: same meaning: stricter: names the items that are negated; until now the case did not look at the negation. By the words: what stands after "not", "no" or "rather than" in its clause is negated; not the sensitivity analysis after "but".
- `cases.yaml: Where they could not reach consensus, a third author was consulted.`: same meaning: stricter: names the items that are negated; until now the case did not look at the negation. By the words: what stands after "not", "no" or "rather than" in its clause is negated; not the third person, in the main clause.
- `choose_folder.js: the end of the file`: same meaning: waits as before; an error of `setInputFiles` that comes after the page has the folder is no longer thrown from nowhere.
- `compare_tests.py: text_of`: behaviour: all of `evaluation/` and the browser tests are looked at, not three scripts and the Python tests alone (docs/architecture/development.md).
- `compare_tests.py: main`: behaviour: all of `evaluation/` and the browser tests are looked at, not three scripts and the Python tests alone (docs/architecture/development.md).
- `compare_tests.py: changed`: behaviour: a browser test is compared by its statements and their order; Python files as before.
- `compare_tests.py: reasons`: same meaning: an empty line after an entry, as before the heading of a release, does not make it a new one.
- `make_pdf.py: make_pdf`: wrong test: the font F2, which no test used, pointed to the text of the first page.
- `make_pdf.py: make_layout_pdf`: same meaning: draws what it drew before; new are bookmarks, filled rectangles, links with an action, and groups of rows and spans in tables.
- `make_pdf.py: _structure`: same meaning: the tables are written by `_group`, which also writes groups of rows.
- `test_about.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_annotation.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_batch.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_boxes.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_citations.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_cli.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_corpus.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_equations.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_examples.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_export.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_letter_marks.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_map.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_numbers.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_parse.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_pdf.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_pdf_links.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_pdf_quality.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_pdf_signs.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_phrases.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_places.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_profile_options.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_rulebook.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_study_outputs.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_supplements.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_table_errors.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_tte_pipeline.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_xml.py: check`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_consistency.py: numbers`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_consistency.py: headings`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_consistency.py: how the cases are judged`: same meaning: `bool(ok)`, so that a check that gets no True or False is counted too, and does not stop the count at the end.
- `test_agree.py: the 95% intervals of kappa and alpha hold the true value in about 95% of 600 samples`: same meaning: the same samples, condition and true values; the values and widths found are kept for the new check after it.
- `test_annotation.py: reference table: one row per paper, reference values as 1 / 0 / empty`: wrong test: accepted 1 or 0; the person wrote "Yes ", so it is 1.
- `test_batch.py: folder: papers only, sorted, no subfolders`: wrong test: the paper without Methods did not name NVivo at all, so that "NVivo in the introduction is not counted" could not fail; its introduction names it now.
- `test_cerqual_profile.py: how the cases are judged`: same meaning: stricter: rows are also taken through `keep_parts`, as in a run, so that the parts the profile reads are tested too; the sentences and wanted rows from before are unchanged.
- `test_transparency_profile.py: how the cases are judged`: same meaning: stricter: rows are also taken through `keep_parts`, as in a run, so that the parts the profile reads are tested too; the sentences and wanted rows from before are unchanged.
- `test_tte_profile.py: how the cases are judged`: same meaning: stricter: rows are also taken through `keep_parts`, as in a run, so that the parts the profile reads are tested too; the sentences and wanted rows from before are unchanged.
- `test_matcher.py: how the cases are judged`: same meaning: stricter: a case that does not say what is negated means that nothing is.
- `test_evaluation.py: sets file: supplements folder read relative to its folder`: same meaning: a second set, the same papers and judgements without the supplements.
- `test_evaluation.py: run with supplements: the checklist file counts, a mention does not`: wrong test: the run without supplements had no judgement on PRISMA at all, so its count was 0 whatever the tool did. With the judgements: paper_a has it in the checklist only, so it is missed (FN 1), and paper_b has none (TN 1).
- `test_map.py: ppi_difference: no false change when the tool is worse in one group`: same meaning: the same samples and condition; the widths are kept for the new check after it.
- `test_map.py: ppi_pair: intervals hold the true values with errors shared by the items`: same meaning: the same samples and condition; the widths are kept for the new check after it.
- `test_map.py: ppi_cluster: covers the rate of all journals where PPI++ does not`: same meaning: the same samples and condition; the widths are kept for the new check after it.
- `test_map.py: ppi: scores: rate, lambda and variance by hand`: wrong test: without `statistics.covariance` (Python 3.9) lambda was compared with itself; the covariance is now written out.
- `test_map.py: --eligible without a screening column: all papers count for the tool, and there is no screening.csv`: wrong test: looked for the letter x anywhere in the file, which "max" or "approx" would have given too; now both items have a rate.
- `test_number_items.py: refused`: wrong test: a function that gave back a text with these words passed; only an error does now.
- `test_number_items.py: name`: wrong test: a function that gave back a text with these words passed; only an error does now.
- `test_number_items.py: ... and none for a number that is no longer asked`: wrong test: passed also when the command failed and said nothing; it has to end well and name the workbook.
- `test_other_tools.py: f'a run given as {wrong!r} is refused'`: wrong test: passed also when the command went on after its message; it has to end with the status 2 of a wrong argument.
- `test_pdf.py: ... and the running text around it is joined`: wrong test: looked for words that the page does not have, so it could not fail; a sentence of the running text now goes on after the abstract, and has to be whole.
- `test_pdf.py: ... no mark of them is left in the rows`: wrong test: compared the rows with each other, which all rows with the mark would have passed; now no row has it.
- `test_pdf.py: ... with their text`: wrong test: passed also when no text was found; the page has the text of the Methods and of the appendix.
- `test_pdf_links.py: pdf_doc: outline_titles of a PdfDoc`: wrong test: compared nothing with nothing, as the PDF had no bookmarks; now a PDF with five, and the pages they name.
- `test_phrases.py: f'{ph}: a run of hyphens is searched quickly'`: same meaning: a clock that is not set back while the test runs.
- `test_tables.py: ... also in letters as large as the running text`: wrong test: accepted any one of three texts, of which one was in no table; now the names of all five towns on each page.
- `test_tests.py: run`: same meaning: can also put other files in the made-up repository; without them as before.
- `viewer_browser.js: the page before`: wrong test: `true`, which cannot fail; now the page that is shown.
- `viewer_browser.js: viewer/index.html with a JSON file shows PDFs too`: wrong test: when the PDF did not open, the test clicked for it; that it opens by itself is now a check.
- `compare.py: main`: behaviour: it writes no reference from final answers that are not all settled, unless `--allow-unsettled` is given (CHANGELOG.md, docs/rates.md). What it counts is the same.
- `test_agree.py: compare takes the final file and says what is not settled (eligibility first)`: behaviour: the same call, now with `--allow-unsettled`. That it stops without it, and writes nothing, is a check of its own.
- `test_cli.py: all modules import as a package`: same meaning: also the new module `explain`.
- `test_map.py: ... with a screening it is enough for screening.csv`: behaviour: `--cluster` is not among the options refused with `--eligible` any more: there is an estimate for it (docs/statistics.md, Eligible papers and numbers).
- `test_numbers.py: MethodTraceError is a ValueError (refused above catches both)`: behaviour: `--cluster` is not refused with `--numbers` any more, as in the line above; `--dsl` still is.
- `test_parse.py: f'refused: {words} ({Path(args[-1]).name})'`: same meaning: one more case, `--format md` with a .jsonl file; the others as before.

## 0.9.2

- `test_pdf.py: cut_of`: same meaning; the helper also takes the font of the running text, which the new checks need. The checks
  that used it before do not give it.

## 0.9.1

- `test_website.py: no script and no picture in them`: behaviour: a page of the web site can have
  pictures (CHANGELOG.md). That there is no script is still checked, and a new check says that every
  picture is on the site itself.
- `test_numbers.py: ... but one by PPI++, as far below the mean as above it`: behaviour: this check is unchanged; the one
  before it ("equal numbers: no width, no error") is counted with it. When all numbers are equal, the judged ones and the
  tool's, there is no interval, as for the judged papers alone, in place of one without a width, which would claim
  that the mean is known exactly (docs/statistics.md, "Means of numbers").
- `test_numbers.py: ... it is below it, and its interval is on both sides`: behaviour: the size of the small-sample term
  comes from the judged numbers (10 to 12), no longer also from the tool's (up to 22), so the interval is narrower. It may
  still lie below the smallest number, which is what the check is about; a new check has the variance worked out by hand.
- `test_consistency.py: numbers`: wrong test: "every active item has a match" was also asked of items that may have none:
  one with `kind: number`, whose number comes from an entry of `values`, and the one on eligibility, which a person decides
  (docs/rates.md). None of the bundled files has such an item yet. A number item now needs an entry with its id and
  `per_paper`; for all others the check asks what it asked before, and a new check has made-up items of each kind.

## 0.9.0

- `test_cli.py: all modules import as a package`: behaviour: the list has the new module `about`.
- `test_pdf_links.py: extract_sentences: the same sentences with the text checks asked for`: behaviour: what is asked for with the text checks now also has the paper's DOI, empty here (docs/batch.md, `papers.csv`).
- `test_cli.py: all modules import as a package`: behaviour: the list has the new modules `paper_values` and `map_numbers`.
- `test_cli.py: import methodtrace: the names for Python programs`: behaviour: four more functions of `ppi.py` can be imported from the package.
- `test_numbers.py: ... but one by PPI++, upwards from the smallest value seen`: wrong test: it expected the interval of a mean to stop at the smallest number seen. A mean is no rate: the interval now goes as far below it as above it.
- `test_numbers.py: command`: behaviour: every map also writes `paper_flow.csv`, the numbers of papers at each step, so the check on the files without `--reference` has it (its name is new too).
- `test_cli.py: all modules import as a package`: behaviour: the list has the new modules `rates_svg` and `run_record`.
- `compare.py: reference_table`: behaviour: an item that asks for a number (`kind: number`, new) is not in the table of 1 / 0; its numbers go to `--reference-numbers`. Yes / no items are written as before.
- `compare.py: main`: behaviour: new options `--values` and `--reference-numbers` for these items. The hits files can be left out only with one of them, and the results of yes / no items are counted and printed as before.
- `test_study_outputs.py: ... and in short`: behaviour: the line also gives the share of papers with the same number and its Clopper-Pearson interval (2 of 6: 33%, 4% to 78%); the counts are the same.
- `test_number_items.py: ... no such row for a yes / no item, and one in the table printed`: same meaning: now two checks; the second also asks for the alpha in that row, which was printed as "-".

## 0.8.0

- `test_tables.py: ... not for a later part of a table`: behaviour: headings printed again without a tag
  are read from the page (CHANGELOG.md), so the part has a header row above its six rows; the check names
  the text and the role of each row now.
- `test_tables.py: the next part of a tagged table keeps its tags, with the headings of the first part`:
  behaviour: the same; the header row is row 1 of page 2, so "Ward 13", the third ward, is in row 4.
- `test_tables.py: tagged_cells`: same meaning: a helper; None in place of a tag now gives a text without one.
- `tables_vs_xml.py: signs`: behaviour: powers of ten have a "^" now (CHANGELOG.md), and the minus of an
  exponent ("10^-5") still counts as no sign of its own, as in "10-5" of the other tools.
- `test_cli.py: all modules import as a package`: behaviour: the list has the new modules `pdf_equations` and `letter_marks`.
- `test_cli.py: all modules import as a package`: same meaning: `__init__` is no module to import by its name; it has a check of its own.
- `test_export.py: format and schema version`: behaviour: a table has its `level`, so the format has a new version (docs/batch.md).
- `test_pdf.py: joined letters and mathematical letters are read as plain ones`: behaviour: the micro sign becomes the Greek letter that it stands for, in PDF and XML text (docs/architecture/pdf.md, `GREEK`).
- `test_values.py: f'... {_text}'`: wrong test: "10^4-3" was given as a range from 10000 to 1000. `lower` cannot be above `upper`, and an exponent that does not go up shows no range, so the value is 10^4 alone.
- `test_places.py: the viewer reads this schema version`: behaviour: the same; files of version 4 can be opened as before.
- `test_letter_marks.py: f'article: {name}'`: same meaning: five cases were added to the list; the others are unchanged.
- `test_xml.py: _name`: same meaning: five cases were added to the list; the others are unchanged.

## 0.7.0

- `test_annotate.py: only these parts`: behaviour: the data of a page without the server has `schema_version`, so that a page can refuse a task that is newer than itself (docs/rates.md, `--task`).
- `test_annotate.py: the page is not told how the tool looks for an item`: behaviour: each item has `definition`, a hash of the words the person reads, so that answers to an older definition can be marked (docs/rates.md, `upgrade-workbook`).
- `compare.py: read_records`: same meaning: the rows of a workbook are read as before, in `record_rows`; a CSV of `methodtrace annotate` can be given too (CHANGELOG.md).
- `compare.py: main`: same meaning: a help text, and a CSV that is not such a file is refused with a message; the counting is unchanged.
- `test_export.py: format and schema version`: behaviour: the JSON has the places of the evidence
  in the PDF, so its version is 4 (CHANGELOG.md).
- `test_cli.py: all modules import as a package`: behaviour: the list of modules has the new
  one, `pdf_places` (docs/architecture/outputs.md); the others are unchanged.
- `viewer_files.py: paper`: behaviour: the viewer shows tables too (CHANGELOG.md), so the
  second page can have one below its text; without `below` the page is as before.
- `viewer_files.py: main`: behaviour: the made-up papers have tables, one of them printed
  sideways, and batch and export are run with `--tables`; what the papers had stays.
- `test_annotate.py: the page has only these parts`: behaviour: the page is told which item is on
  eligibility, and what several people had said (`decide`, `methodtrace agree`; CHANGELOG.md), so its
  data have two more parts; the others are unchanged.
- `test_cli.py: the annotation page imports as a package`: same meaning: one more module that must
  import without openpyxl, `agree`; the others are unchanged.
- `annotate_browser.js: settle, one file: the CSV has the same columns, the settled answers and those of each person`:
  behaviour: a page without the server has only the name of the items file (CHANGELOG.md), so that column is left out here
  and has a check of its own; the rest is unchanged.

## 0.6.0

- `test_profile_options.py: f'{name} is refused when the profile is loaded'`: same meaning: two
  cases (a pattern that is `false`, and one that is an empty list) were added to the list; the
  others are unchanged.
- `test_parse.py: figures and references`: behaviour: a figure has `bbox` and
  `caption_bbox` too, null for XML, which has no pages (docs/parsed_papers.md).
- `make_pdf.py: make_layout_pdf`: same meaning: two new options for made-up pages
  (`page_keys`, `form`); without them a page is as before but for one more space in it.
- `test_cli.py: all modules import as a package`: behaviour: there is a new module,
  `pdf_boxes`, and the check lists every module.
- `test_export.py: values.csv rows go to their paper`: same meaning: the made-up
  value of a table has a row group too, for the new check on it; what this check asks
  for is as before.
- `tables_vs_xml.py: load`: same meaning: the file is opened as the csv module asks
  (`newline=""`), so a line break inside a cell stays as it is written; line breaks
  do not count in the comparison, and no measure is different.
- `tables_vs_xml.py: neighbours`: wrong test: the rows of each part of a table are counted
  from 1, so for two parts on one page row 1 of both was taken as one row, and right
  tables counted as wrong. The parts are now apart. Found by looking at such
  tables on their pages; the new check uses pairs counted by hand.
- `test_pdf.py: f'a formula is no heading: {_line}'`: same meaning: four cases were added
  to the list; the others are unchanged.
- `test_pdf.py: f'... but this may be one: {_line}'`: same meaning: four cases were added
  to the list; the others are unchanged.
- `test_tables.py: between`: same meaning: a new option `again` for the new checks; without
  it the helper does what it did.
- `test_corpus.py: OpenAlex: a read that times out is tried again`: same meaning: the
  retries moved from `sample_openalex` to `web` (CHANGELOG.md). Only the module that
  the test replaces functions in is different.
- `test_profile_options.py: f'{name} is refused when the profile is loaded'`: same meaning: four
  cases were added to the list; the cases of before are unchanged.
- `test_tables.py: ... nor at an edge of it`: behaviour: a heading at the left
  edge of its column now stands over the columns right of it that have no name
  (CHANGELOG.md). It has a new name, and a new check asks for the right edge.
- `test_tables.py: ... nor half a height off the left edge of its own column`:
  behaviour: the same rule; a new check has 0.75 heights, which is too far.
- `test_map.py: --cluster: few clusters are named in the note`: behaviour: the note now
  warns by the clusters with the rarer value, not below 50 clusters (CHANGELOG.md). Here
  they are 6.7 of 20, enough. A new check with this name part has an item of every sixth
  journal, which is warned of.
- `test_map.py: --cluster: differences_ppi.csv has the cluster-robust difference`:
  behaviour: the same rule: no warning here; the new check looks at the note of a
  difference too.

## 0.5.0

- `test_tables.py: f'places from the page: {_name}'`:
  same meaning: two more cases, of a heading that starts at the first column
  (docstring of `places_from_grid`); the other cases are as they were.
- `compare.py: reference_table`:
  behaviour: a retired item without `match` gets no column (CHANGELOG.md
  0.5.0), as retired items with one. No bundled items file has such an item, so
  no result changes.
- `test_map.py: ppi: a tool that agrees with the sample moves the rate towards the tool's`:
  behaviour: the interval of the judged papers alone is Wilson's, and `gain` the ratio of the
  two widths squared (CHANGELOG.md 0.5.0; docs/statistics.md, Section 3). With 20 judged of
  120 papers it is narrower than that of PPI++, so the check asks for the smaller
  variance, which is what it was about.
- `test_map.py: ppi: no judged paper with the item: rate 0, upper end z sqrt(2) / n`:
  behaviour: the interval of the judged papers alone is Wilson's, and `gain` the ratio of the
  two widths squared (CHANGELOG.md 0.5.0; docs/statistics.md, Section 3). The two parts on the
  sample alone went into a check of their own, with Wilson's upper end for 0 of
  25, z^2 / (25 + z^2).
- `test_map.py: ppi: every paper judged gives the sample's own rate and interval`:
  behaviour: the interval of the judged papers alone is Wilson's, and `gain` the ratio of the
  two widths squared (CHANGELOG.md 0.5.0; docs/statistics.md, Section 3). The PPI++ interval is
  still the sample's normal one with 2/n^2; it is now checked by the formula
  (0.35 x 0.65 / 19 + 2 / 400).
- `test_map.py: ppi_cluster: papers of a journal alike: the journals count`:
  behaviour: the small-sample term with clusters is 2 / (n x effective judged clusters)
  instead of 2/n^2 (CHANGELOG.md 0.5.0; docs/statistics.md, Section 3). By hand: 10 / 9 x 0.025 +
  2 / (20 x 10) = 0.037778, half-width 2.2622 x 0.194365 = 0.4397.
- `test_map.py: ppi_cluster: papers of a journal opposite: they cancel`:
  behaviour: the small-sample term with clusters is 2 / (n x effective judged clusters)
  instead of 2/n^2 (CHANGELOG.md 0.5.0; docs/statistics.md, Section 3). By hand: 2 / (20 x 10).
- `test_map.py: ppi_cluster_difference: what a journal does in both groups cancels`:
  behaviour: the small-sample term with clusters is 2 / (n x effective judged clusters)
  instead of 2/n^2 (CHANGELOG.md 0.5.0; docs/statistics.md, Section 3). By hand: twice
  2 / (20 x 10) = 0.02 is left.
- `test_map.py: ppi_cluster_difference: other journals: the variances add`:
  behaviour: the small-sample term with clusters is 2 / (n x effective judged clusters)
  instead of 2/n^2 (CHANGELOG.md 0.5.0; docs/statistics.md, Section 3). By hand, as in the
  entry above.
- `test_map.py: --cluster: few clusters are named in the note`:
  behaviour: with the new small-sample term the interval of few clusters is no
  longer too narrow as a rule (table in docs/statistics.md), so the note says
  "may be" instead of "is probably".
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
- `test_cli.py: all modules import as a package`: behaviour: `pdf_text`,
  `pdf_layout` and `table_grid` were split into more modules (CHANGELOG.md), and
  the check lists every module.
- `test_pdf_quality.py: the names of the columns`: behaviour: papers.csv has the
  new column `reading_lost_letters` (CHANGELOG.md, docs/architecture/outputs.md).
- `test_pdf.py: sideways text given as one line is cut where the next line starts`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_lines` (CHANGELOG.md). Only the module's name is different.
- `test_pdf.py: the size of a sideways line is its height along the text`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_lines` (CHANGELOG.md). Only the module's name is different.
- `test_pdf.py: font_of`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_lines` (CHANGELOG.md). Only the module's name is different.
- `test_pdf.py: cut_of`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_lines` (CHANGELOG.md). Only the module's name is different.
- `test_pdf.py: is_bolder`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_lines` (CHANGELOG.md). Only the module's name is different.
- `test_pdf.py: last_line_cut`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_lines` (CHANGELOG.md). Only the module's name is different.
- `test_tables.py: on_two_pages`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_tables` (CHANGELOG.md). Only the module's name is different.
- `test_tables.py: drawn_lines`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_tables` (CHANGELOG.md). Only the module's name is different.
- `test_tables.py: ... also from the lines drawn on the page`: same meaning: a function that it calls or replaces moved from
  `pdf_layout` to `pdf_tables` (CHANGELOG.md). Only the module's name is different.

## 0.4.0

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

## 0.3.0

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
