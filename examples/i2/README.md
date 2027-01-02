# A profile of your own: I² of meta-analyses

This is an **example of how to write a profile**, not a tool for studies of I². It was never evaluated, and the five papers
are made up. It is small on purpose: one item to answer with yes or no, and one number.

- [`items_i2.yaml`](items_i2.yaml) says what a person looks for: the definitions.
- [`i2.yaml`](i2.yaml) says what the tool looks for: words, and the parts of the paper where they count.

## Run it

From this folder:

    methodtrace batch i2.yaml papers/ --out results/

`paper_item_table.csv` has the answers to yes or no, `paper_values.csv` the numbers:

| paper | `random_effects` | `I2` | the right I² |
|---|---|---|---|
| i2_a | 1 | 62 | 62 |
| i2_b | 0 | 48.5 | 48.5 |
| i2_c | 1 | 30 | 30 |
| i2_d | 0 | none | none |
| i2_e | 1 | 12 | **71** |

| paper | what it shows |
|---|---|
| i2_a | The abstract has the number. In the text, "above 50%" is a cut-off and does not count. |
| i2_b | "No random-effects model was fitted" is not a yes. The number is in the results. |
| i2_c | The number is only in a table. |
| i2_d | The only I² is a cut-off in the methods: `none`. |
| i2_e | **A wrong number.** The first I² of the abstract is that of four of the twelve studies. |

## The definition and the rule are not the same

The definition asks for the I² of the main meta-analysis. The tool cannot know which one that is, so the rule takes the first I² of the
abstract, then of the results, then of the tables. That is often the same number, and sometimes not, as in i2_e. So write
the definition first, without thinking of the tool, and then find out how often the rule is right.

The examples in `items_i2.yaml` are sentences that must count, and sentences that must not. `methodtrace check i2.yaml` tries them on the rules.

`results/values.csv` has every I² with its sentence, and in `used` which one was taken.

## Before you use a profile of your own

1. Write the words on one set of papers, and count the errors on papers you have not seen.
2. Read its rule book, or give it to someone who knows the field: `methodtrace rulebook i2.yaml --out rulebook.md`.
3. Judge a random sample of the papers of your study. `map --numbers` then corrects the mean, and the differences between
   groups, for the errors of the tool: [Means of numbers](../../docs/rates.md#means-of-numbers---numbers).

More on profiles: [docs/profiles.md](../../docs/profiles.md). More on numbers: [docs/tables.md](../../docs/tables.md#values-valuescsv).
