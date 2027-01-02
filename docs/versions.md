# What a new version changes

MethodTrace is at 0.x: it is still being changed, and its accuracy on new papers has not been published yet. This page
says what you can rely on from one version to the next.

## For one study, use one version

A new version can read a paper a little differently, or judge it differently, because an error was corrected. So read all papers of a
study with the same version, and name it in your paper ([how to cite](../README.md#how-to-cite)):

    pip install "methodtrace==0.10.0"

The same version, with the same versions of the packages it uses and the same files, gives the same output on every run. The output
says what made it: `batch_run.json` has the options, the versions of the tool, the profile and the items file, and the SHA-256 of these two, and
`papers.csv` that of every paper.

## What the numbers of a version mean

| Version | What it may change |
|---|---|
| 0.10.0 to 0.10.**1** | corrections: results can differ where they were wrong. Nothing is renamed or taken away |
| 0.10 to 0.**11** | also new functions, other definitions of items, and names changed or taken away |
| a `.dev` version | the state between two releases: do not use it for a study |

[CHANGELOG.md](../CHANGELOG.md) has every change. A release that needs you to do something, such as reading papers
again, says so at its top.

## What stays as it is

These change only with a new middle number (0.10 to 0.11), and the changelog then says what to write instead:

- the names of the commands and their options;
- the ids of the items of the bundled profile: `coi`, `fund`, `reg`, `data`, `code`, `reporting`;
- the names of the files of `batch` and `map`, and these columns:

| File | Columns |
|---|---|
| `paper_item_table.csv` | `paper_id` and one for each item, with 1, 0 or empty |
| `paper_items.csv` | `paper_id`, `item_id`, `mode`, `found`, `evidence`, `tool_version`, `profile_version`, `items_version` |
| `papers.csv` | `paper_id`, `file`, `input_type`, `error`, `reading`, `reading_notes`, `tool_version`, `profile_version`, `items_file`, `file_sha256`, `doi`, `year`, `journal` |
| `hits/PAPER_ID.csv` | `paper_id`, `page`, `part`, `section`, `dimension`, `item`, `match`, `sentence`, `negation_suspected` |
| `rates_ppi.csv` of `map` | `column`, `item_id`, `mode`, `group_by`, `group`, `judged`, `tool_only`, `ppi_rate`, `ppi_ci_low`, `ppi_ci_high`, `sample_rate`, `sample_ci_low`, `sample_ci_high` |
| `differences_ppi.csv` of `map` | `column`, `item_id`, `group_by`, `group`, `compared_with`, `rate`, `rate_compared_with`, `difference`, `ci_low`, `ci_high` |
| `rates.csv` of `map` | `item_id`, `mode`, `group_by`, `group`, `papers`, `found`, `raw_rate`, `corrected_rate`, `corrected_ci_low`, `corrected_ci_high` |

New columns can come at any time and in any place, so take a column **by its name, not by its position**. The JSON of `parse` and `export` has a
`schema_version`, which goes up when its form changes.

What you write yourself keeps working in the same way: a profile, an items file, a workbook with judgements. If the form of one of
them has to change, the tool says what to change, or `upgrade-workbook` does it.

Not promised: the wording of messages, how the pictures look, and the functions in `src/` that the documentation does not name.

## When it will be 1.0

When the accuracy of the bundled profile on new papers, judged by people, has been published. Until then, take the corrected rates with
a [judged sample of your own](rates.md).
